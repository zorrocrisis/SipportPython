"""
The final log pool as the C# mod writes it (final_pool.json), and the two LLM inputs built from it.

    {
      "events": [{"full": "<full log line>", "label": "<description>[xN][V|NV]"}, ...],   # time-ordered
      "memory": [{"full": "<full dialogue log line>", "label": "Norbert said '...'",
                  "related": ["<full log line of an event in 'events'>", ...],
                  "sources": ["<full log line>", ...]}, ...]                              # optional
    }

"events" are this session's sifted events. "memory" are the earlier dialogue lines the reference
channel put in the pool, each with the events it was paired with ("related") and, if known, the
event logs it was itself written from ("sources", from the provenance file).

Narrative input (generate_from_logs): the event labels, then a "### Said in earlier sessions ###"
section with each memory line and its related events as text.
Dialogue input (generate_from_narrative): the narrative, then "### Source Logs ###" with the events
numbered [1]..[n] and the memory section numbered on from [n+1], each memory line with the numbers of
its related events. resolve_sources() maps the numbers a dialogue entry cites back to full log lines;
a cited memory line stands for its own sources when it has them.

The same format is built by experiments/corpus_generate.py for the offline corpus.
"""

import json
import re

MEMORY_HEADER = "### Said in earlier sessions ###"   # named in prompts/narrative.txt and dialogue_from_narrative.txt
TAGS = re.compile(r"(\[x\d+\])?(\[N?V\])?\s*$")
ID = re.compile(r"_ID_([^_]+)_")


def load_pool(path):
    """The pool file as {"events": [...], "memory": [...]}; raises ValueError if it isn't one."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get("events"), list):
        raise ValueError(f"{path} is not a final pool file (a JSON object with an 'events' list)")
    events = [e for e in data["events"] if isinstance(e, dict) and str(e.get("label") or "").strip()]
    memory = [m for m in data.get("memory") or [] if isinstance(m, dict) and str(m.get("label") or "").strip()]
    return {"events": events, "memory": memory}


def is_pool_file(path):
    """Whether path is a final_pool.json (as opposed to the older one-line-per-log text pool)."""
    return bool(path) and str(path).lower().endswith(".json")


def plain(label):
    """A label without its [xN][V|NV] tags."""
    return TAGS.sub("", str(label)).strip()


def _key(full):
    m = ID.search(full or "")
    return m.group(1) if m else (full or "").strip()


def related_indices(pool):
    """For each memory entry, the 0-based indices of its related events in pool["events"]."""
    index = {}
    for i, e in enumerate(pool["events"]):
        index.setdefault(_key(e.get("full")), i)
    out = []
    for m in pool["memory"]:
        rel = []
        for full in m.get("related") or []:
            i = index.get(_key(full))
            if i is not None and i not in rel:
                rel.append(i)
        out.append(rel)
    return out


def memory_section(pool, numbered):
    """The "### Said in earlier sessions ###" section ("" without memory), memory in file order (oldest first)."""
    events, n = pool["events"], len(pool["events"])
    rows = []
    for k, (m, rel) in enumerate(zip(pool["memory"], related_indices(pool))):
        if numbered:
            rows.append(f"[{n + k + 1}] {plain(m['label'])} (related source logs of this session: "
                        + (", ".join(f"[{j + 1}]" for j in rel) or "none") + ")")
        else:
            rows.append(f"- {plain(m['label'])}" + "".join(
                f"\n  Related event this session: {plain(events[j]['label'])}" for j in rel))
    return "\n\n" + MEMORY_HEADER + "\n" + "\n".join(rows) if rows else ""


def narrative_input(pool):
    return "\n\n".join(e["label"] for e in pool["events"]) + memory_section(pool, numbered=False)


def dialogue_input(narrative, pool):
    sources = "\n".join(f"[{i + 1}] {e['label']}" for i, e in enumerate(pool["events"]))
    return narrative.strip() + "\n\n### Source Logs ###\n" + sources + memory_section(pool, numbered=True)


def resolve_sources(cited, pool):
    """
    (full source log lines, numbers out of range) for the numbers a dialogue entry cites. An event
    number gives its full line; a memory number gives the memory line's own sources, or the memory
    line itself when it has none.
    """
    events, memory = pool["events"], pool["memory"]
    out, bad = [], []
    for x in cited:
        if 1 <= x <= len(events):
            lines = [events[x - 1].get("full") or events[x - 1]["label"]]
        elif len(events) < x <= len(events) + len(memory):
            m = memory[x - len(events) - 1]
            lines = [s for s in m.get("sources") or [] if isinstance(s, str) and s.strip()] \
                or [m.get("full") or m["label"]]
        else:
            bad.append(x)
            continue
        for s in lines:
            if s not in out:
                out.append(s)
    return out, bad
