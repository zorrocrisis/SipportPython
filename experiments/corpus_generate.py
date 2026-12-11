"""
Offline generation for the session corpus (corpus/README.md §7).

For each colony, session by session, and for each condition, builds the session's pool as the game's
story pipeline (F11) would, generates the narrative and the dialogue with a frozen model and prompts,
and writes the dialogue in the game's log format. That dialogue is the RC reference for the next
session only (s3 sees s2's dialogue, not s1's).

Conditions (each one is its own chain s1 -> s2 -> s3, since a session's dialogue depends on its pool):
  original    the RC scores past dialogue lines by their own text (what the game does today)
  provenance  the RC scores each past dialogue line through its source logs

Both: share 0.5, 12 logs, AC seed 42, CC `nearest`, NCD, every event a CC candidate.

Extra conditions (only with --conditions): original_filtered and provenance_filtered, the same but the
CC's candidates are only the AC's cluster representatives at NCD 0.5 (paths.CC_FILTER_THRESHOLD). The
first round of these was generated with --no-cast-block and --dialogue-prompt
experiments/corpus_prompts/dialogue_from_narrative_sources_round1.txt, so they differ from the first
round's original/provenance only in the CC candidates (s1 is identical, all from the LLM cache).

Cast block: the game's generated_cast_block.txt lines of this session and the earlier ones (latest
status wins), kept for the actors named in the pool (see cast_block_for). The first round (C01-C03)
was generated without one; --no-cast-block reproduces that.

Sessions that already have generated/<condition>/ are kept; --overwrite regenerates them.
s1 has no earlier dialogue, so the AC fills the whole pool (as in the game); s1 is the same in both
conditions and the LLM cache makes the second one free.

Generation:
  narrative  the game's prompt (prompts/narrative.txt) on the pool, as the game sends it
  dialogue   experiments/corpus_prompts/dialogue_from_narrative_sources.txt: the game's dialogue
             prompt plus a `sources` field. Its input is the narrative followed by the pool's logs,
             numbered; each line cites the logs it is about. A cited past dialogue line is replaced by
             its own sources, so every line's provenance ends in event logs. Both conditions use this
             step, so their dialogue is produced the same way.

Dialogue logs are written as the game writes them (DialogueManager.LogDialogue):
  V._SL_Timestamp_{t}_Location_{speaker's last place}_ID_SD{n}x{k}_Actors_{speaker}, {listener}_FullInfo_{speaker} said '{line}'
stamped just after the session's last event, one minute (60 ticks) apart. "[N]" becomes the listener's
name; listeners are the other colonists in turn (offline there is no meeting to pick them).

LLM outputs are cached in corpus/_llm_cache/ (key: input, bios, prompt, model, mode), so a rerun
makes no new API calls. Writes only corpus/<colony>/<session>/generated/.

  python -m experiments.corpus_generate [--colony C01] [--system-certs] [--dry-run] [--overwrite] [--no-cast-block]
                                        [--conditions original_filtered provenance_filtered] [--dialogue-prompt FILE]

The *_spread_checked conditions run the dialogue through check_dialogue (near-copies of earlier lines,
one source cited by too many lines) and retry with corrections, up to MAX_RETRIES times.
"""

import argparse
import difflib
import hashlib
import json
import re
import time
from functools import cached_property
from pathlib import Path

from experiments.common import ncd, paths
from experiments.common.context import PilotContext
from experiments.common.data import (dedup_key, description_of, load_bios_text, load_session_events,
                                     parse_colonists, parse_line)
from experiments.common.pool import compose_pool, merge_pool, pipeline_targets, run_ac
from experiments.common.simulate import build_pool

CORPUS = paths.REPO_ROOT / "corpus"
CACHE = CORPUS / "_llm_cache"
SOURCES_PROMPT = paths.EXPERIMENTS_DIR / "corpus_prompts" / "dialogue_from_narrative_sources.txt"
SESSION_DIR = re.compile(r"^s(\d+)$", re.IGNORECASE)

SHARE, TOTAL, AC_SEED, VARIANT = 0.5, 12, 42, "nearest"
# How many previous sessions' generated dialogue the RC reads. Every run before Dec 2026 read only the
# previous session's (1); outputs with another value go to generated/<condition>_ref<N>/.
REFERENCE_SESSIONS = 2
# condition -> (does the RC score past dialogue through its sources?, CC candidates, reference share)
CONDITION_SPECS = {
    "original": (False, "all", SHARE),
    "provenance": (True, "all", SHARE),
    "original_filtered": (False, "filtered", SHARE),
    "provenance_filtered": (True, "filtered", SHARE),
    # Same as original/provenance; meant for --dialogue-prompt .../dialogue_from_narrative_sources_memorable.txt
    "original_memorable": (False, "all", SHARE),
    "provenance_memorable": (True, "all", SHARE),
    # Same again; meant for --dialogue-prompt .../dialogue_from_narrative_sources_spread.txt
    # ([NV] explained and only hinted at, lines spread over sources, no repeating earlier lines)
    "original_spread": (False, "all", SHARE),
    "provenance_spread": (True, "all", SHARE),
    # Spread, plus the check-and-retry harness on the dialogue (see check_dialogue)
    "original_spread_checked": (False, "all", SHARE),
    "provenance_spread_checked": (True, "all", SHARE),
    # Spread v2 (.../dialogue_from_narrative_sources_spread_v2.txt): adds a JSON example, the colonist roster and
    # line count, a glossary of log terms, stricter [NV] hints and one addressee per line; with and without the harness
    "original_spread_v2": (False, "all", SHARE),
    "provenance_spread_v2": (True, "all", SHARE),
    "original_spread_v2_checked": (False, "all", SHARE),
    "provenance_spread_v2_checked": (True, "all", SHARE),
    # Memory: earlier dialogue lines in their own section, after the events, each with the events the RC paired
    # it with; meant for --narrative-prompt .../narrative_memory.txt and
    # --dialogue-prompt .../dialogue_from_narrative_sources_memory.txt (the continuous-role prompts)
    "original_memory": (False, "all", SHARE),
    "provenance_memory": (True, "all", SHARE),
    # Reference share 0.25: the RC fills 3 of the 12 places instead of 6
    "original_share25": (False, "all", 0.25),
    "provenance_share25": (True, "all", 0.25),
    # CC variant `cap` with cap 1: at most one event per dialogue line, each event once
    "original_cap1": (False, "all", SHARE, "cap", 1),
    "provenance_cap1": (True, "all", SHARE, "cap", 1),
    # Both: candidates are the AC's cluster representatives, and at most one event per dialogue line
    "original_filtered_cap1": (False, "filtered", SHARE, "cap", 1),
    "provenance_filtered_cap1": (True, "filtered", SHARE, "cap", 1),
}
# Conditions whose prompts get the earlier dialogue as a labelled memory section (see run_session)
MEMORY_CONDITIONS = {"original_memory", "provenance_memory"}
# Conditions whose dialogue goes through check_dialogue, with up to MAX_RETRIES corrected retries
CHECKED_CONDITIONS = {"original_spread_checked", "provenance_spread_checked",
                      "original_spread_v2_checked", "provenance_spread_v2_checked"}
MAX_RETRIES = 2
COPY_NCD = 0.30   # below this, a line copies (or barely rewords) an earlier dialogue line; calibrated on C01-C03
# Conditions without a CC variant use VARIANT (`nearest`, the game's)
CONDITIONS = ("original", "provenance")   # the default run
TICKS_BETWEEN_LINES = 60


# ---------------------------------------------------------------------------
# Context: the pilot's, on a corpus session, with provenance read from the generated files
# ---------------------------------------------------------------------------
class CorpusContext(PilotContext):
    def __init__(self, sources_by_id=None, cc_candidates="all", **kw):
        super().__init__(reference_kind="dialogue", cc_candidates=cc_candidates, cc_similarity="ncd", **kw)
        self.sources_by_id = sources_by_id   # {dialogue _ID_: [source full lines]} or None (original)

    @cached_property
    def provenance(self):
        if self.sources_by_id is None:
            return None
        by_index = {d: list(self.sources_by_id.get(self.dialogue.id_of(u), []))
                    for d, u in enumerate(self.dialogue.unique)}
        return {"sources": by_index, "missing_ids": [], "used_suggested": [],
                "lines_without_sources": [self.dialogue.id_of(self.dialogue.unique[d])
                                          for d, s in by_index.items() if not s]}


# ---------------------------------------------------------------------------
# LLM (cached)
# ---------------------------------------------------------------------------
def generate(bios, content, mode, prompt_file=None, dry_run=False, cast_block=None, prompt_vars=None):
    import story_llm
    model = story_llm.get_model_url()
    prompt = prompt_file.read_text(encoding="utf-8") if prompt_file else story_llm.get_prompt(mode)
    # Placeholders such as <<COLONISTS>> (a prompt without them is unchanged, and so are its cache keys)
    for k, v in (prompt_vars or {}).items():
        prompt = prompt.replace(k, v)
    # The cast block joins the key only when there is one, so replies cached without it stay valid
    parts = [content, bios, prompt, model, mode, 0] + ([cast_block] if cast_block else [])
    key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:20]
    CACHE.mkdir(parents=True, exist_ok=True)
    cache = CACHE / f"{key}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8")), False
    if dry_run:
        return None, True
    original_get_prompt = story_llm.get_prompt
    if prompt_file:
        story_llm.get_prompt = lambda m: prompt if m == mode else original_get_prompt(m)
    t_start = time.perf_counter()
    try:
        text, usage = story_llm.generate_story_llm(bios, content, mode=mode, cast_block=cast_block,
                                                   return_usage=True)
    finally:
        story_llm.get_prompt = original_get_prompt
    rec = {"text": text, "usage": usage, "model": model, "mode": mode, "key": key, "cast_block": cast_block,
           "seconds": round(time.perf_counter() - t_start, 2),
           "prompt_file": str(prompt_file.relative_to(paths.REPO_ROOT).as_posix()) if prompt_file else f"prompts/{mode}.txt"}
    cache.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return rec, True


def parse_dialogue(text):
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        t = t.rstrip()
        if t.endswith("```"):
            t = t[:-3]
    start, end = t.find("["), t.rfind("]")
    t = t[start:end + 1]
    try:
        return json.loads(t), False
    except json.JSONDecodeError:
        # The model sometimes copies the prompt's field list: `- colonist: "..."` (seen also: `| colonist:`,
        # `:colonist:`) instead of `"colonist": "..."`
        fixed = re.sub(r'(?m)^(\s*)[^\w\s"{}\[\]]?\s*"?([A-Za-z_]+)"?\s*:', r'\1"\2":', t)
        try:
            return json.loads(fixed), True
        except json.JSONDecodeError:
            pass
        # Seen too: every key left out (`: "Yoko 'Stumpy' Price",`). The prompt fixes the field order, so the
        # keys are put back by position within each object.
        fields = ["colonist", "line", "reported", "reply", "sources"]
        out, k = [], 0
        for row in t.splitlines():
            if row.strip().startswith("{"):
                k = 0
            m = re.match(r"^(\s*):\s*", row)
            if m and k < len(fields):
                row = f'{m.group(1)}"{fields[k]}": ' + row[m.end():]
                k += 1
            out.append(row)
        return json.loads("\n".join(out)), True


def spoken(text):
    """The spoken words of a dialogue line or a logged one, without speaker and addressee(s), lowercased."""
    t = re.sub(r"^.*? said '", "", text.strip())
    t = re.sub(r"'(\[x\d+\]\[N?V\])?$", "", t)
    # "[N], ...", "Krystal, Stumpy, ..."
    t = re.sub(r"^\s*((\[N\]|\[\d+\]|[A-Z][\w'-]*)\s*,\s*)+", "", t)
    return t.lower().strip()


def check_dialogue(entries, earlier_lines):
    """
    The harness's check on one dialogue reply. Returns (violations for meta, corrections for the retry).
      copy           a line within NCD COPY_NCD of an earlier dialogue line that was in the pool
      concentration  a source cited by more lines than max(2, lines // 4)
    """
    violations, corrections = [], []
    refs = [spoken(x) for x in earlier_lines]
    if refs:
        for k, e in enumerate(entries):
            said = spoken(str(e.get("line", "")))
            if not said:
                continue
            d = ncd.ncd_rect([said], refs)[0]
            j = int(d.argmin())
            if d[j] < COPY_NCD:
                violations.append(f"copy: line {k + 1} is NCD {d[j]:.2f} from an earlier line ({said!r} ~ {refs[j]!r})")
                corrections.append(f"Line {k + 1} (\"{said}\") repeats an earlier dialogue line almost word for word. "
                                   "Write something new instead: a reaction, a follow-up, or what came of it.")
    limit = max(2, len(entries) // 4)
    cites = {}
    for k, e in enumerate(entries):
        raw = e.get("sources") or []
        flat = [y for x in raw for y in (x if isinstance(x, list) else [x])] if isinstance(raw, list) else [raw]
        for x in {str(x) for x in flat}:
            cites.setdefault(x, []).append(k + 1)
    for src, lines in sorted(cites.items(), key=lambda kv: -len(kv[1])):
        if len(lines) > limit:
            violations.append(f"concentration: source [{src}] cited by {len(lines)} lines (limit {limit})")
            corrections.append(f"Source [{src}] is the topic of {len(lines)} lines (lines {', '.join(map(str, lines))}); "
                               f"at most {limit} lines may be about the same source. Use other source logs instead.")
    return violations, corrections


# ---------------------------------------------------------------------------
# Pools
# ---------------------------------------------------------------------------
def build_ac_only(events):
    """s1: no earlier dialogue, so no RC pairs; the AC fills the pool (FinalPoolComposer step 2)."""
    total, quota = pipeline_targets(TOTAL, SHARE)
    ac = run_ac(events, total, AC_SEED)
    ref_logs, ac_logs = compose_pool([], ac["ranked_full"], total, quota)
    label = lambda line: events.label(description_of(line)) [len(description_of(line)):]  # noqa: E731
    pool = merge_pool(ref_logs, ac_logs, label)
    entries = [{"channel": "AC", "kind": "event", "full": l} for l in ac_logs]
    return {"pool": pool, "entries": entries, "pairs": [], "quota": quota}


def numbered_pool(built):
    """The pool as the LLM sees it, with the full line behind each entry (oldest first)."""
    full_by_desc = {}
    for e in built["entries"]:
        full_by_desc.setdefault(description_of(e["full"]), e["full"])
    out = []
    for line in built["pool"]:
        desc = re.sub(r"(\[x\d+\]\[N?V\])$", "", line)
        out.append({"label": line, "full": full_by_desc[desc]})
    return out


# ---------------------------------------------------------------------------
# Cast block: the game's cast lines, carried over between sessions, for the actors in this pool
# ---------------------------------------------------------------------------
CAST_LINE = re.compile(r"^-\s*(?P<name>[^:(]+?)\s*(\([^)]*\))?\s*:")


def cast_block_for(session_dirs, pool_text, colonist_shorts):
    """
    The game writes generated_cast_block.txt for its own (F9) pool, with each actor's status at that
    moment. The offline pool is different, so the cast is rebuilt from every cast line of this colony up
    to this session (a later session's line replaces an earlier one for the same name, so the status is
    the latest), keeping the actors whose name appears in the pool. Actors from earlier sessions carry
    over (e.g. raiders killed in s1 and buried in s2). Colonists are never in the cast.
    """
    lines = {}
    for sdir in session_dirs:
        f = sdir / "generated_cast_block.txt"
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = CAST_LINE.match(line.strip())
            if m:
                lines[m.group("name")] = line.strip()
    keep = [line for name, line in lines.items()
            if name not in colonist_shorts and re.search(rf"\b{re.escape(name)}\b", pool_text)]
    return "\n".join(keep) + "\n" if keep else None


# ---------------------------------------------------------------------------
# Colonists: the name the game logs (Name.ToStringShort) and where they were last seen
# ---------------------------------------------------------------------------
def colonist_names(bios_text, events):
    out = {}
    lines = [parse_line(f) for f in events.log_dict]
    jobs = [p for p in lines if p and p["tag"] == "JOB"]
    for c in parse_colonists(bios_text):
        cands = [x for x in (c.nick, c.first, c.last) if x]
        counts = {x: sum(p["desc"].startswith(x + " ") for p in jobs) for x in cands}
        short = max(cands, key=lambda x: counts[x])
        mine = [p for p in jobs if p["desc"].startswith(short + " ")]
        last = max(mine, key=lambda p: p["ts"]) if mine else None
        out[c.full_name] = {"short": short, "loc": last["loc"] if last else "(0, 0, 0)"}
    return out


def match_colonist(name, names):
    if name in names:
        return name
    low = name.lower()
    for full, v in names.items():
        if low in (full.lower(), v["short"].lower()) or v["short"].lower() in low.split():
            return full
    return None


# ---------------------------------------------------------------------------
# One session
# ---------------------------------------------------------------------------
def last_timestamp(path):
    last = 0
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            p = parse_line(line)
            if p:
                last = max(last, p["ts"])
    return last


def output_name(cond, reference_sessions):
    """
    The output folder of a condition: its name when the RC reads only the previous session's dialogue
    (how every earlier run was made), with "_ref<N>" when it reads the last N sessions'.
    """
    return cond if reference_sessions == 1 else f"{cond}_ref{reference_sessions}"


def run_session(colony, sdir, n, cond, earlier, dry_run, use_cast=True, overwrite=False,
                dialogue_prompt=SOURCES_PROMPT, narrative_prompt=None, reference_sessions=1):
    """
    earlier: list of (session dir, n) before this one (same colony).
    Returns a summary dict; writes sdir/generated/<cond>/, unless it already exists and overwrite is off.
    """
    use_provenance, cc_candidates, share, *rest = CONDITION_SPECS[cond]
    variant, cap = rest if rest else (VARIANT, None)
    out = output_name(cond, reference_sessions)
    gen = sdir / "generated" / out
    if (gen / "meta.json").exists() and not overwrite:
        return {"session": sdir.name, "cond": cond, "new_calls": 0, "kept": True}
    events_path = sdir / "formatted_event_logs.txt"
    bios_text = load_bios_text(sdir / "character_bios.txt")

    # RC reference: the generated dialogue of the last `reference_sessions` sessions in this condition (and
    # output). Each line's provenance comes from its own session and already ends in event logs.
    ref_lines, sources_by_id = [], {}
    for edir, _ in earlier[-reference_sessions:]:
        eg = edir / "generated" / out
        if not (eg / "dialogue_logs.txt").exists():
            raise RuntimeError(f"{eg} has no dialogue_logs.txt: run the earlier session first")
        ref_lines += [l for l in (eg / "dialogue_logs.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
        prov = json.loads((eg / "provenance.json").read_text(encoding="utf-8"))
        sources_by_id.update({k: v["sources"] for k, v in prov.items()})

    if ref_lines:
        gen.mkdir(parents=True, exist_ok=True)
        ref_path = gen / "rc_reference.txt"
        ref_path.write_text("\n".join(ref_lines) + "\n", encoding="utf-8")
        ctx = CorpusContext(events_path=events_path, dialogue_path=ref_path,
                            bios_path=sdir / "character_bios.txt", session_name=f"{colony}_{sdir.name}",
                            sources_by_id=sources_by_id if use_provenance else None,
                            cc_candidates=cc_candidates)
        built = build_pool(ctx, share, TOTAL, variant, seed=AC_SEED, **({"cap": cap} if cap else {}))
        events = ctx.events
        pairs = [{"dialogue_id": ctx.dialogue_id(p["d"]), "event": ctx.events.unique[p["e"]],
                  "distance": round(float(p["ncd"]), 4)} for p in built["pairs"]]
    else:
        events = load_session_events(events_path, name=f"{colony}_{sdir.name}")
        built = build_ac_only(events)
        pairs = []

    pool = numbered_pool(built)
    kind_of = {description_of(e["full"]): ("RC dialogue" if e["kind"] == "reference" else
                                           "RC event" if e["channel"] == "CC" else "AC")
               for e in built["entries"]}
    memory = cond in MEMORY_CONDITIONS
    if memory:
        # Earlier dialogue lines leave the event list for their own section, after the events
        is_ref = lambda p: kind_of.get(description_of(p["full"])) == "RC dialogue"  # noqa: E731
        pool = [p for p in pool if not is_ref(p)] + [p for p in pool if is_ref(p)]
        n_events = sum(not is_ref(p) for p in pool)
        # The RC's pairings, kept to the events in the pool: earlier line id -> [pool index]
        index_of = {description_of(p["full"]): i for i, p in enumerate(pool)}
        related = {}
        for pr in pairs:
            i = index_of.get(pr["event"])
            if i is not None and i < n_events and i not in related.setdefault(pr["dialogue_id"], []):
                related[pr["dialogue_id"]].append(i)

        def plain(p):
            return p["label"].rsplit("[x", 1)[0].strip()

        def memory_section(numbered):
            rows = []
            for i in range(n_events, len(pool)):
                rel = related.get(dedup_key(pool[i]["full"]), [])
                if numbered:
                    rows.append(f"[{i + 1}] {plain(pool[i])} (related source logs of this session: "
                                + (", ".join(f"[{j + 1}]" for j in rel) or "none") + ")")
                else:
                    rows.append(f"- {plain(pool[i])}" + "".join(f"\n  Related event this session: {plain(pool[j])}"
                                                             for j in rel))
            # Runs with one reference session used the old header (and its prompts); see output_name
            header = "### Said in the previous session ###" if reference_sessions == 1 else "### Said in earlier sessions ###"
            return "\n\n" + header + "\n" + "\n".join(rows) if rows else ""

        pool_text = "\n\n".join(p["label"] for p in pool[:n_events]) + memory_section(False)
    else:
        pool_text = "\n\n".join(p["label"] for p in pool)

    names = colonist_names(bios_text, events)
    cast_block = cast_block_for([e for e, _ in earlier] + [sdir], pool_text,
                                {v["short"] for v in names.values()}) if use_cast else None

    narr, new1 = generate(bios_text, pool_text, "narrative", narrative_prompt, dry_run=dry_run, cast_block=cast_block)
    if narr is None:
        return {"session": sdir.name, "cond": cond, "new_calls": 2, "pending": True}
    if memory:
        sources_block = "\n".join(f"[{i + 1}] {p['label']}" for i, p in enumerate(pool[:n_events])) \
            + memory_section(True)
    else:
        sources_block = "\n".join(f"[{i + 1}] {p['label']}" for i, p in enumerate(pool))
    dial_input = narr["text"].strip() + "\n\n### Source Logs ###\n" + sources_block
    prompt_vars = {"<<COLONISTS>>": ", ".join(names), "<<LINE_COUNT>>": str(3 * len(names))}
    dial, new2 = generate(bios_text, dial_input, "dialogue_from_narrative", dialogue_prompt, dry_run=dry_run,
                          cast_block=cast_block, prompt_vars=prompt_vars)
    if dial is None:
        return {"session": sdir.name, "cond": cond, "new_calls": 1 + new1, "pending": True}
    entries, repaired = parse_dialogue(dial["text"])
    harness = None
    if cond in CHECKED_CONDITIONS:
        # Check and retry: a failed reply is asked again with the corrections appended (a new input, so a new
        # cache entry: reruns replay the same retries). The reply with the fewest violations is kept.
        earlier_lines = [p["label"] for p in pool if kind_of.get(description_of(p["full"])) == "RC dialogue"]
        attempts = []
        while True:
            violations, corrections = check_dialogue(entries, earlier_lines)
            attempts.append({"key": dial["key"], "violations": violations, "seconds": dial.get("seconds"),
                             "dial": dial, "entries": entries, "repaired": repaired})
            if not violations or len(attempts) > MAX_RETRIES:
                break
            retry_input = (dial_input + "\n\n### Corrections ###\nA previous answer broke these rules. Write the "
                           "whole JSON array again, keeping the rules above, without these problems:\n"
                           + "\n".join(f"- {c}" for c in corrections))
            dial, new = generate(bios_text, retry_input, "dialogue_from_narrative", dialogue_prompt,
                                 dry_run=dry_run, cast_block=cast_block, prompt_vars=prompt_vars)
            if dial is None:
                return {"session": sdir.name, "cond": cond, "new_calls": new1 + new2 + 1, "pending": True}
            new2 += new
            entries, repaired = parse_dialogue(dial["text"])
        best = min(attempts, key=lambda a: len(a["violations"]))   # first among equals
        dial, entries, repaired = best["dial"], best["entries"], best["repaired"]
        harness = {"copy_ncd": COPY_NCD, "max_retries": MAX_RETRIES, "kept_attempt": attempts.index(best) + 1,
                   "attempts": [{k: a[k] for k in ("key", "violations", "seconds")} for a in attempts]}

    # Dialogue -> game log lines + provenance
    order = list(names)
    t0 = last_timestamp(events_path)
    turn, log_lines, provenance, problems = {}, [], {}, []
    if harness and harness["attempts"][harness["kept_attempt"] - 1]["violations"]:
        problems += [f"harness: kept attempt {harness['kept_attempt']} still has: {v}"
                     for v in harness["attempts"][harness["kept_attempt"] - 1]["violations"]]
    if repaired:
        problems.append("the dialogue reply was not valid JSON (`- field:` instead of `\"field\":`); repaired")
    for k, entry in enumerate(entries):
        if "colonist" not in entry:
            # A misspelt key (seen: "sscolonist", ",colonist", "kolonist")
            key = next((x for x in entry if x.lower().endswith("colonist")), None) or \
                next((x for x in entry if difflib.SequenceMatcher(None, x.lower(), "colonist").ratio() >= 0.8), None)
            if key:
                entry["colonist"] = entry.pop(key)
                problems.append(f"line {k + 1}: field {key!r} read as 'colonist'")
        speaker = match_colonist(str(entry.get("colonist", "")), names)
        if speaker is None:
            problems.append(f"line {k + 1}: unknown colonist {entry.get('colonist')!r}, skipped")
            continue
        others = [c for c in order if c != speaker] or [speaker]
        # In turn, but not someone the line itself talks about ("Norbert, Norbert needs to ...")
        said = str(entry.get("line", ""))
        free = [c for c in others
                if not re.search(rf"\b{re.escape(names[c]['short'])}\b", said, re.IGNORECASE)] or others
        start = turn.get(speaker, 0)
        listener = next(others[(start + j) % len(others)] for j in range(len(others))
                        if others[(start + j) % len(others)] in free)
        turn[speaker] = start + 1
        s_short, l_short = names[speaker]["short"], names[listener]["short"]
        line = str(entry.get("line", ""))
        if re.match(r"\s*\[\d+\],", line):
            # A source number in place of the [N] placeholder ("[4], I hauled ...")
            problems.append(f"line {k + 1}: {line.split(',', 1)[0].strip()!r} in place of '[N]'; read as '[N]'")
            line = re.sub(r"^\s*\[\d+\],", "[N],", line)
        text = line.replace("[N]", l_short).replace("\n", " ").strip()
        did = f"SD{n}x{k + 1:02d}"
        ts = t0 + TICKS_BETWEEN_LINES * (k + 1)
        log_lines.append(f"V._SL_Timestamp_{ts}_Location_{names[speaker]['loc']}_ID_{did}"
                         f"_Actors_{s_short}, {l_short}_FullInfo_{s_short} said '{text}'")

        cited = []
        raw = entry.get("sources") or []
        # Accept [[1], [4]] (the model copying the "[1]" numbering) as [1, 4]
        flat = [y for x in raw for y in (x if isinstance(x, list) else [x])] if isinstance(raw, list) else [raw]
        for x in flat:
            try:
                x = int(x)
            except (TypeError, ValueError):
                continue
            if 1 <= x <= len(pool) and x not in cited:
                cited.append(x)
        if not cited:
            problems.append(f"{did}: no valid sources cited ({entry.get('sources')!r})")
        srcs = []
        for x in cited:
            full = pool[x - 1]["full"]
            # A cited past dialogue line stands for its own sources
            inherited = sources_by_id.get(dedup_key(full)) if parse_line(full)["tag"] == "SL" else None
            for s in (inherited or [full]):
                if s not in srcs:
                    srcs.append(s)
        provenance[did] = {"cited": cited, "sources": srcs}

    gen.mkdir(parents=True, exist_ok=True)   # only now: a dry run that stops early leaves no empty folder
    (gen / "pool.txt").write_text(pool_text + "\n", encoding="utf-8")
    (gen / "narrative.md").write_text(narr["text"].strip() + "\n", encoding="utf-8")
    (gen / "dialogue.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    (gen / "dialogue_logs.txt").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    (gen / "provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding="utf-8")
    meta = {"colony": colony, "session": sdir.name, "condition": cond,
            "params": {"share": share, "total": TOTAL, "ac_seed": AC_SEED, "cc_variant": variant,
                       **({"cc_cap": cap} if cap else {}),
                       "cc_candidates": cc_candidates, "similarity": "ncd", "cast_block": cast_block},
            "output": out, "reference_session_limit": reference_sessions,
            "reference_sessions": [e.name for e, _ in earlier[-reference_sessions:]], "reference_lines": len(ref_lines),
            "model": narr["model"], "narrative_prompt": (Path(narrative_prompt).resolve().relative_to(paths.REPO_ROOT).as_posix()
                                 if narrative_prompt else "prompts/narrative.txt"),
            "dialogue_prompt": Path(dialogue_prompt).resolve().relative_to(paths.REPO_ROOT).as_posix(),
            "llm_cache_keys": {"narrative": narr["key"], "dialogue": dial["key"]},
            "pool": [{"n": i + 1, "channel": kind_of.get(description_of(p["full"]), "?"), "label": p["label"],
                      "id": dedup_key(p["full"])} for i, p in enumerate(pool)],
            "rc_pairs": pairs, **({"harness": harness} if harness else {}), "problems": problems}
    (gen / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    write_summary(gen / "summary.md", meta, narr["text"], log_lines, provenance, pool)
    return {"session": sdir.name, "cond": cond, "new_calls": new1 + new2, "lines": len(log_lines),
            "rc_in_pool": sum(p["channel"] != "AC" for p in meta["pool"]), "problems": problems}


def write_summary(path, meta, narrative, log_lines, provenance, pool):
    L = [f"# {meta['colony']} / {meta['session']} / {meta['condition']}", "",
         f"Model `{meta['model']}`. RC reference: "
         f"{', '.join(meta['reference_sessions']) or 'none (first session: AC only)'}"
         f" ({meta['reference_lines']} dialogue lines).", "", "## Pool (as the LLM receives it, oldest first)", "",
         "| # | channel | log |", "|---|---|---|"]
    L += [f"| {p['n']} | {p['channel']} | {p['label'].replace('|', '/')} |" for p in meta["pool"]]
    if meta["rc_pairs"]:
        L += ["", "RC pairs (in the order the CC returned them; the pool takes them until its quota is full):", "",
              "| dialogue line | event | distance |", "|---|---|---|"]
        L += [f"| {p['dialogue_id']} | {p['event'].replace('|', '/')} | {p['distance']} |" for p in meta["rc_pairs"]]
    cast = meta["params"].get("cast_block")
    L += ["", "## Cast block", "", "```", cast.strip(), "```"] if cast else ["", "## Cast block", "", "none"]
    L += ["", "## Narrative", "", narrative.strip(), "", "## Dialogue (as logged) and cited sources", "",
          "| id | line | cites |", "|---|---|---|"]
    for line in log_lines:
        did = dedup_key(line)
        L.append(f"| {did} | {description_of(line).replace('|', '/')} | "
                 f"{', '.join(str(x) for x in provenance[did]['cited']) or '-'} |")
    if meta["problems"]:
        L += ["", "## Problems", ""] + [f"- {p}" for p in meta["problems"]]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def sessions_of(cdir):
    out = [(int(m.group(1)), d) for d in cdir.iterdir() if d.is_dir() and (m := SESSION_DIR.match(d.name))]
    return [(d, n) for n, d in sorted(out)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--colony", action="append", help="colony folder name (default: all)")
    ap.add_argument("--system-certs", action="store_true", help="verify HTTPS against the OS certificate store")
    ap.add_argument("--dry-run", action="store_true", help="build pools and count the API calls needed; call nothing")
    ap.add_argument("--overwrite", action="store_true",
                    help="regenerate sessions that already have generated/<condition>/ (default: keep them)")
    ap.add_argument("--no-cast-block", action="store_true", help="send no cast block (as this round was generated)")
    ap.add_argument("--conditions", nargs="+", choices=list(CONDITION_SPECS), default=list(CONDITIONS),
                    help="conditions to generate (default: original provenance)")
    ap.add_argument("--narrative-prompt", type=Path, default=None,
                    help="narrative prompt file (default: prompts/narrative.txt, the game's)")
    ap.add_argument("--dialogue-prompt", type=Path, default=SOURCES_PROMPT,
                    help="dialogue prompt file (default: the current one; "
                         "experiments/corpus_prompts/dialogue_from_narrative_sources_round1.txt is the first round's)")
    ap.add_argument("--reference-sessions", type=int, default=REFERENCE_SESSIONS,
                    help="how many previous sessions' dialogue the RC reads (default %(default)s). Outputs go to "
                         "generated/<condition>_ref<N>/; with 1 they go to generated/<condition>/, where every "
                         "earlier run (made with 1) is")
    a = ap.parse_args()
    if a.reference_sessions < 1:
        ap.error("--reference-sessions must be at least 1")
    if a.system_certs:
        import truststore
        truststore.inject_into_ssl()

    colonies = [CORPUS / c for c in a.colony] if a.colony else \
        sorted(d for d in CORPUS.iterdir() if d.is_dir() and not d.name.startswith(("_", ".")))
    calls = 0
    for cdir in colonies:
        sess = sessions_of(cdir)
        for cond in a.conditions:
            for i, (sdir, n) in enumerate(sess):
                r = run_session(cdir.name, sdir, n, cond, sess[:i], a.dry_run,
                                use_cast=not a.no_cast_block, overwrite=a.overwrite,
                                dialogue_prompt=a.dialogue_prompt.resolve(),
                                narrative_prompt=a.narrative_prompt.resolve() if a.narrative_prompt else None,
                                reference_sessions=a.reference_sessions)
                cond_out = output_name(cond, a.reference_sessions)
                calls += r["new_calls"]
                if r.get("kept"):
                    print(f"{cdir.name}/{sdir.name} {cond_out}: already generated, kept (--overwrite to redo)")
                    continue
                if r.get("pending"):
                    print(f"{cdir.name}/{sdir.name} {cond_out}: needs the LLM (dry run stops this chain here)")
                    break
                print(f"{cdir.name}/{sdir.name} {cond_out}: {r['lines']} dialogue lines, {r['rc_in_pool']} RC logs in pool, "
                      f"{r['new_calls']} new calls" + (f"; problems: {r['problems']}" if r["problems"] else ""))
    print(f"done; {calls} new API calls" + (" needed" if a.dry_run else ""))


if __name__ == "__main__":
    main()
