# Session corpus: recording protocol and layout

The corpus for the two-channel sifting study: several colonies, each played over several sessions. While playing you **record logs only**. Narrative and dialogue are generated **offline**, session by session, so every condition (original dialogue, provenance, later variants) can be generated from the same logs, with the same frozen model and prompts, and with provenance known by construction.

Target: **at least 3 colonies × 3 sessions** (the handoff's goal was 5 × 3).

Check the corpus at any time with:

```
python -m experiments.corpus_validate
```

---

## 1. What a session is

**One session = one map load = one log folder.** The mod creates a new folder under `SaveData/SipportLogs/<date>` each time a map is loaded (`ModPaths.SetLoggingFolder`). Play a session in one sitting: load, play, press F9, save, quit. Don't reload mid-session; that starts a new folder and splits the session in two.

**Sessions are 1 in-game day, 6h to 21h.** The night between two sessions (21h to 6h) is played in its own load, so it gets its own log folder. Those night folders aren't part of the corpus and aren't sifted, but **keep them** (don't delete them): if something notable happens overnight, it would otherwise fall between sessions. Note anything notable from a night in the next session's `notes.md`.

## 2. Before you record anything

1. **Finalise the definition of interesting continuity** in [`CONTINUITY.md`](CONTINUITY.md). The session plans and, later, the gold matches should both follow it.
2. **Fix the play settings** you'll keep the same within a colony: session length (1 in-game day per session, 6h to 21h, see §1), game speed habits, and whether dev mode is allowed (yes, but only for planned events, see §4).
3. **Keep in-game dialogue out of the recordings.** Dialogue the game shows is also written into `event_logs.txt` (the pilot's session 1 has 4 such lines), and `MainEventLogGatherer` triggers dialogue checks periodically while `ModConfig.EnableSupport` is on. Turn that off for recording, or at least don't load or trigger dialogue (L, K, F10, LeftAlt, M). The validator warns if dialogue lines turn up in an event log.

## 3. Per colony

1. Start a new colony with the design from §5. Keep the storyteller, difficulty and scenario the same as the other colonies; vary biome, map and starting colonists.
2. Create `corpus/<colony_id>/` (e.g. `c01_tundra`) and copy [`_templates/colony.md`](_templates/colony.md) into it as `colony.md`. Fill in the set-up.

## 4. Per session

**Before playing**

1. Create `corpus/<colony_id>/s<n>/` (`s1`, `s2`, ...).
2. Copy [`_templates/session_plan.md`](_templates/session_plan.md) into it and write the plan: the colony's design (§5), the planned event and when to trigger it, if any. Keep it short.

**While playing**

3. Load the colony (session 1: the new colony; later sessions: the previous session's save).
4. Play normally for the agreed length. Trigger planned events with dev mode when needed (raids, arrivals), so they happen reliably. Everything else stays natural.
5. Don't use the in-game story pipeline (F1, N, M, LeftControl, LeftAlt) as data. It's fine to look, but its outputs come from a different configuration.

**At the end of the session**

6. Press **F9** once. It runs the sifting step only (no LLM call) and writes `formatted_event_logs.txt` into the session's log folder.
7. Save the game and note the save name.
8. Copy from the session's `SaveData/SipportLogs/<date>/` folder into `corpus/<colony_id>/s<n>/`:
   - `event_logs.txt`
   - `formatted_event_logs.txt`
   - `character_bios.txt`
9. Write `notes.md` (template in `_templates/`): what actually happened, anything surprising, and the save name. Write the gold later from what happened, not from the plan.
10. Run the validator.

**Order matters:** session *n*'s dialogue is generated from session *n* only, before session *n+1* is analysed. Recording ahead is fine; the offline steps run in sequence.

## 5. Colony designs (first round)

Each colony gets one design and is played for **3 sessions of 1 in-game day (6h to 21h)**. Only the planned event differs; everything else is the same across colonies.

| colony | design | planned event | why |
|---|---|---|---|
| **c01** | normal playthrough | none: progress the colony, trigger nothing | baseline: how much continuity arises from ordinary play |
| **c02** | raid | a raid at about the **5-minute mark (real time) of s1** (dev mode) | a strong thread early on: its aftermath (injuries, burials, prisoners, repairs) carries into s2 and s3 |
| **c03** | noteworthy event | **Refugee pod crash** in **s1** (dev mode): a refugee crashes nearby in a transport pod, downed; rescue and heal them, and accept them if they offer to join | a new character, no fight: character continuity (the newcomer's recovery, joining, relationships and integration), with time to develop within s1 and beyond |

Planned events always happen in **session 1**, so two later sessions (s2, s3) can show their consequences. The RC links each session's dialogue to the next session, so an event in s3 would have no later session to continue in.

**Kept the same across colonies:** storyteller and difficulty (one baseline, e.g. Cassandra Classic at a fixed difficulty), scenario, session length, game-speed habits. Write them in each `colony.md`.

**Varied across colonies:** biome, map and starting colonists, so the three colonies aren't the same colony three times.

**Notes:**

- "Nothing triggered" doesn't mean "nothing happens": the storyteller's own events (raids, visitors, illnesses) still occur in every colony. Record them in `notes.md` like everything else.
- After the planned event, play normally. Don't steer later sessions towards the event's consequences; whether they show up is part of what's being measured.
- **Limitation:** each design has one colony, so a difference between colonies can't be separated from the design (c02 might show more continuity because of the raid, or because of that colony). A second round with the designs swapped across new colonies would separate the two.

## 6. Layout

```
corpus/
  README.md                    this protocol
  CONTINUITY.md                what counts as interesting continuity (author)
  _templates/                  colony.md, session_plan.md, notes.md
  <colony_id>/
    colony.md                  set-up: storyteller, biome, colonists, settings   (author)
    s1/
      session_plan.md          written before playing                             (author)
      event_logs.txt           raw log, from SaveData/SipportLogs/<date>/         (game)
      formatted_event_logs.txt written by F9                                      (game)
      character_bios.txt       colonists at the end of the session                (game)
      notes.md                 what happened, save name                           (author)
      generated/               offline outputs, one folder per condition          (scripts)
        <condition>/           pool, narrative, dialogue_logs.txt, provenance
      gold/                    gold matches and topic tags for this session       (author, later)
    s2/
    ...
```

Files marked *author* are never overwritten by scripts. `generated/` is written only by the offline scripts and can be regenerated.

## 7. After recording (offline, not part of the protocol)

For each colony, in session order:

1. Build session *n*'s pool and generate its narrative and dialogue for each condition (frozen model and prompts; outputs cached). Write the dialogue in the game's log format, stamped on the event clock (just after session *n*'s last event), with provenance recorded from the pool that produced it.
2. Use that dialogue as the RC reference for session *n+1*.
3. Write gold matches and topic tags for session *n+1* from what happened, following `CONTINUITY.md`.

Steps 1 and 2 are done by:

```
python -m experiments.corpus_generate [--colony C01] [--system-certs] [--dry-run] [--overwrite] [--no-cast-block]
                                      [--conditions ...] [--dialogue-prompt FILE]
```

Sessions that already have `generated/<condition>/` are kept, so a new colony can be added without touching the others; `--overwrite` regenerates them.

- **Conditions**, each its own chain s1 → s2 → s3: `original` (the RC scores past dialogue by its own text, as the game does today) and `provenance` (the RC scores each past dialogue line through its source logs). Both: share 0.5, 12 logs, AC seed 42, CC `nearest`, NCD, every event a CC candidate.
- **Filtered conditions** (generated only when asked for with `--conditions original_filtered provenance_filtered`): the same two chains, but the CC's candidates are only the AC's cluster representatives at NCD 0.5, so near-duplicate events collapse into one candidate. The first round was generated with `--no-cast-block --dialogue-prompt experiments/corpus_prompts/dialogue_from_narrative_sources_round1.txt` (the dialogue prompt before the vocative rule), so it differs from `original`/`provenance` only in the CC candidates; s1 is identical and came entirely from the LLM cache.
- **"Memorable" conditions** (C03 only so far): `original_memorable` and `provenance_memorable`, generated with `--colony C03 --conditions original_memorable provenance_memorable --no-cast-block --dialogue-prompt experiments/corpus_prompts/dialogue_from_narrative_sources_memorable.txt`. That prompt is the first round's plus one sentence ("Talk about the events the colonists would still remember and bring up days later, and cite those."), so these chains differ from `original`/`provenance` only in that sentence. s1's narrative is shared; its dialogue is not.
- **"Spread" conditions** (C03 only so far): `original_spread` and `provenance_spread`, generated with `--colony C03 --conditions original_spread provenance_spread --no-cast-block --dialogue-prompt experiments/corpus_prompts/dialogue_from_narrative_sources_spread.txt`. That prompt is the first round's plus:
  - an explanation of the `[xN]`/`[V]`/`[NV]` tags and of source logs that are earlier dialogue lines;
  - a request to spread the lines over different source logs, with no single activity dominating;
  - a rule that only a colonist who took part in an `[NV]` event knows what happened, and the others may only hint at it (a sound, tracks, unease);
  - a rule not to repeat earlier dialogue lines;
  - a rule that source numbers go only in `sources`, never in the line.

  The prompt went through three runs on 2026-12-04, and only the last is kept. The first explained `[NV]` wrongly as "colonists didn't see it" (it means off-screen for the player). The second produced lines that started with a source number instead of `[N]`. `corpus_generate` now repairs and flags that case.
- **"Spread, checked" conditions** (C03 only so far): `original_spread_checked` and `provenance_spread_checked`. They use the same command and prompt as "spread", plus a check-and-retry harness on the dialogue (`check_dialogue` in `corpus_generate.py`). A reply fails the check if:
  - a line is within NCD 0.30 of an earlier dialogue line that was in the pool (a copy or a light rewording; calibrated on C01–C03), or
  - a source is cited by more than max(2, lines/4) lines.

  A failed reply is asked again with the corrections appended to the input, up to 2 retries, and the reply with the fewest violations is kept. Every attempt is cached, so a rerun replays the same retries. `meta.json` → `harness` lists each attempt's violations and seconds, and leftover violations go to `problems`. The first attempt is the same call as the "spread" condition, so it comes from the cache.
- **"Spread v2" conditions** (C03 only so far): `original_spread_v2` and `provenance_spread_v2`, plus `_checked` versions with the harness. Generated with `--dialogue-prompt experiments/corpus_prompts/dialogue_from_narrative_sources_spread_v2.txt` (and `--no-cast-block`). The prompt is "spread" plus:
  - a literal JSON example;
  - the colonist roster and line count (`<<COLONISTS>>` and `<<LINE_COUNT>>`, filled in by `corpus_generate` from the session's bios);
  - a glossary of log terms (`(building)`, `(blueprint)`, wild vs named animals);
  - the author's `[NV]` wording, plus a rule that a colonist who didn't take part doesn't know what happened;
  - one addressee per line.
- **"Memory" conditions** (C03 only so far): `original_memory` and `provenance_memory`, generated with `--narrative-prompt experiments/corpus_prompts/narrative_memory.txt --dialogue-prompt experiments/corpus_prompts/dialogue_from_narrative_sources_memory.txt` **with the cast block** (unlike the other conditions). Without it, the LLM read the downed refugee Clover in S1 as an animal, downed by the cassowary grazing nearby.
  - **Input:** the earlier dialogue lines leave the event list for their own section after the events, `### Said in the previous session ###` (with `--reference-sessions 1`, as these runs were made; with 2 or more the section is `### Said in earlier sessions ###`, the header the base prompts in `prompts/` now name, so `_ref2` memory runs should use those prompts rather than the `corpus_prompts/*memory*` ones). Each line comes with the events of this session that the RC paired it with (as text for the narrative, as source numbers for the dialogue).
  - **Prompts:** both describe the LLM's continuous role and that section. The dialogue prompt is otherwise spread v2. The narrative prompt is the game's `prompts/narrative.txt` plus the role and two guidelines: connect earlier lines to this session's events without narrating them as said today, and don't invent earlier events.
  - **Compare with:** spread v2, which has the same dialogue rules but no memory section and no role.
  - **Narrative prompt history:** the glossary of log terms was added, and the game's `[NV]` guideline ("you may be more creative, describing unseen causes…") was replaced with: tell off-screen events briefly, invent no causes, link them to other events only when the logs do. That proved too strict, so it is now: off-screen events may get causes, consequences and links to other events if they stay plausible in the game world and don't contradict the logs. Earlier runs of these conditions are not kept.
- **Share 0.25 conditions** (C03 only so far): `original_share25` and `provenance_share25`, the RC filling 3 of the 12 places instead of 6. Generated with `--colony C03 --conditions original_share25 provenance_share25 --no-cast-block --dialogue-prompt experiments/corpus_prompts/dialogue_from_narrative_sources_round1.txt`, so they differ from `original`/`provenance` only in the share; s1 is identical.
- **Cap 1 conditions** (C03 only so far): `original_cap1` and `provenance_cap1`, with the CC variant `cap` at cap 1: at most one event per dialogue line, each event once, otherwise the game's order. Generated with `--colony C03 --conditions original_cap1 provenance_cap1 --no-cast-block --dialogue-prompt experiments/corpus_prompts/dialogue_from_narrative_sources_round1.txt`, so they differ from `original`/`provenance` only in the CC variant; s1 is identical.
- **Filtered + cap 1 conditions** (C03 only so far): `original_filtered_cap1` and `provenance_filtered_cap1`, both changes together; same command with `--conditions original_filtered_cap1 provenance_filtered_cap1`. In C03, `provenance_filtered_cap1` came out identical to `provenance_filtered` (same pools, so the same cached replies).
- **Cast block**: built from the game's `generated_cast_block.txt` lines of this session and the earlier ones (a later line replaces an earlier one for the same name), keeping the actors named in the pool; colonists are left out. Actors carry over between sessions, e.g. raiders killed in s1 and buried in s2. The status is the one at the end of the session the line came from, so it can be out of date. The first round (C01–C03) was generated **without** a cast block; `--no-cast-block` reproduces that.
- **The RC reference is the last two sessions** (`--reference-sessions`, default 2): session *n*'s RC sees the dialogue of sessions *n−1* and *n−2* (s3 sees s2's and s1's), each line scored through its own session's provenance. Outputs go to `generated/<condition>_ref2/`. Every run before December 2026 used the previous session only (`--reference-sessions 1`, outputs in `generated/<condition>/`): there a thread from s1 reached s3 only if s2's dialogue carried it on. s1 has no reference, so the AC fills its whole pool; s1 is identical in both conditions, and s2 is identical for 1 and 2 reference sessions.
- **Narrative**: the game's prompt (`prompts/narrative.txt`) on the pool, as the game sends it.
- **Dialogue and provenance**: `experiments/corpus_prompts/dialogue_from_narrative_sources.txt`, the game's dialogue prompt plus a `sources` field. Its input is the narrative followed by the pool's logs, numbered, and each line cites the logs it is about. A cited past dialogue line stands for its own sources, so provenance always ends in event logs. Both conditions use this step. The rule "Address only [N]; don't put another name right after '[N],'" was added (to both prompts) after the first round, so C01–C03 were generated without it.
- **Logging**: as `DialogueManager.LogDialogue` writes it (`{speaker} said '{line}'`), one minute apart after the session's last event. "[N]" becomes the listener, picked from the other colonists in turn, skipping anyone the line itself names.
- **Model**: the one `story_llm` is configured with (currently `gemini-3.5-flash-lite`). Replies are cached in `corpus/_llm_cache/`, so reruns make no new calls unless an input changes. A change upstream (a session's dialogue) changes every later session in that chain.
- **Repairs**: replies that aren't valid JSON in a known way (`- field:` instead of `"field":`, a misspelt `colonist` key such as `kolonist`, sources written as `[[1], [4]]`) are repaired and listed under *Problems* in that session's `summary.md`.

Per session and condition, `generated/<condition>/` holds:

| file | what |
|---|---|
| `summary.md` | pool (with channel), RC pairs, narrative, dialogue with cited sources: start here |
| `pool.txt` | the pool as the LLM receives it |
| `narrative.md` | the narrative |
| `dialogue.json` | the dialogue step's reply, parsed |
| `dialogue_logs.txt` | the dialogue as game log lines (the next session's RC reference) |
| `provenance.json` | per dialogue line: cited pool numbers and source log lines |
| `rc_reference.txt` | the earlier sessions' dialogue this session's RC used (not in s1) |
| `meta.json` | parameters, model, prompts, cache keys, pool with channels, RC pairs, problems |

**Known limitations**

- In the first round, colonists who join during a session (C03's Clover, in S2) have no dialogue until the next session, because `character_bios.txt` was written only when the session's map loads. The mod now rewrites it when someone joins, so in later recordings the joiner is in that session's bios. Colonists who leave or die stay in it until the next load.
- One generation per session and condition; LLM variance isn't measured.
- The listener is chosen offline; in the game it is whoever the speaker meets.

Step 3 (gold) is the author's.

**Judged-event gold (comparing conditions).** A gold per reference line can't be shared across conditions, because from s3 on each condition has its own reference dialogue. So the conditions are compared by pooled judging: every event that any compared condition's RC put in a session's pool is judged once.

```
python -m experiments.corpus_gold sheet --colony C03     # blank gold/judged_events.csv per session (never overwrites)
python -m experiments.corpus_gold score --colony C03     # writes <colony>/gold_scores.md
```

In `gold/judged_events.csv`, fill in `strength` (none / weak / medium / high), `kind` (a kind from `CONTINUITY.md`, or other), `continues` (what earlier happening, with its session) and optionally `note`. `picked_by` and `paired_with` are context. By default the compared conditions are `original` and `provenance`, each as baseline, `_cap1`, `_filtered` and `_filtered_cap1`. Scores per condition: share of its RC events with any continuity, share medium or high, mean interest (0 to 3), and recall against all medium/high events in the judged set. Recall only counts events some condition picked, so it is relative, not absolute.
