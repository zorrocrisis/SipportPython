"""
Reading the dialogue LLM's reply ("dialogue_from_narrative" mode) into clean entries.

The prompt asks for a JSON array of {"colonist", "line", "reported", "reply", "sources"} objects,
but flash-class models break the format in a few recurring ways. parse_dialogue() repairs the
ones seen so far and reports each repair, so the C# side receives a clean JSON array:

  - ```json fences or stray text around the array
  - keys written as `- colonist:`, `| colonist:` or `:colonist:` instead of "colonist":
  - every key left out (`: "Yoko 'Stumpy' Price",`): put back by position, since the prompt fixes the order
  - a misspelt colonist key ("kolonist", "sscolonist", ", colonist")
  - a source number in place of the [N] placeholder ("[4], I hauled ...")
  - sources as [[1], [4]] instead of [1, 4]

The same repairs are made by experiments/corpus_generate.py for the offline corpus.
"""

import difflib
import json
import re

FIELDS = ["colonist", "line", "reported", "reply", "sources"]


def _array_text(text):
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        t = t.rstrip()
        if t.endswith("```"):
            t = t[:-3]
    start, end = t.find("["), t.rfind("]")
    if start < 0 or end < start:
        raise ValueError("no JSON array in the dialogue reply")
    return t[start:end + 1]


def _load_array(t):
    """(items, repair note or None)."""
    try:
        return json.loads(t), None
    except json.JSONDecodeError:
        pass
    fixed = re.sub(r'(?m)^(\s*)[^\w\s"{}\[\]]?\s*"?([A-Za-z_]+)"?\s*:', r'\1"\2":', t)
    try:
        return json.loads(fixed), "keys written without quotes (e.g. `- colonist:`); repaired"
    except json.JSONDecodeError:
        pass
    out, k = [], 0
    for row in t.splitlines():
        if row.strip().startswith("{"):
            k = 0
        m = re.match(r"^(\s*):\s*", row)
        if m and k < len(FIELDS):
            row = f'{m.group(1)}"{FIELDS[k]}": ' + row[m.end():]
            k += 1
        out.append(row)
    return json.loads("\n".join(out)), "keys left out; put back by position"


def _flat_sources(raw):
    flat = [y for x in raw for y in (x if isinstance(x, list) else [x])] if isinstance(raw, list) else [raw]
    out = []
    for x in flat:
        try:
            x = int(x)
        except (TypeError, ValueError):
            continue
        if x not in out:
            out.append(x)
    return out


def parse_dialogue(text):
    """
    The entries of a dialogue reply, as (entries, problems).

    entries: [{"colonist", "line", "reported", "reply", "sources": [int]}], in reply order; entries
             without a colonist or a line are dropped (and reported).
    problems: one string per repair or dropped entry.
    Raises ValueError if no JSON array can be read at all.
    """
    items, note = _load_array(_array_text(text))
    if not isinstance(items, list):
        raise ValueError("the dialogue reply is not a JSON array")
    problems = [note] if note else []
    entries = []
    for k, item in enumerate(items):
        if not isinstance(item, dict):
            problems.append(f"entry {k + 1}: not an object, dropped")
            continue
        if "colonist" not in item:
            key = next((x for x in item if x.lower().endswith("colonist")), None) or \
                next((x for x in item if difflib.SequenceMatcher(None, x.lower(), "colonist").ratio() >= 0.8), None)
            if key:
                item["colonist"] = item.pop(key)
                problems.append(f"entry {k + 1}: key {key!r} read as 'colonist'")
        colonist = str(item.get("colonist") or "").strip()
        line = str(item.get("line") or "").strip()
        if not colonist or not line:
            problems.append(f"entry {k + 1}: no colonist or no line, dropped")
            continue
        if re.match(r"\[\d+\],", line):
            problems.append(f"entry {k + 1}: {line.split(',', 1)[0]!r} in place of '[N]'; read as '[N]'")
            line = re.sub(r"^\[\d+\],", "[N],", line)
        sources = _flat_sources(item.get("sources") or [])
        entries.append({"colonist": colonist, "line": line,
                        "reported": str(item.get("reported") or "").strip(),
                        "reply": str(item.get("reply") or "").strip(),
                        "sources": sources})
    return entries, problems


def line_count_problems(entries, colonists, per_colonist):
    """Colonists who didn't get `per_colonist` lines (the prompt asks for exactly that many each)."""
    counts = {c: 0 for c in colonists}
    for e in entries:
        if e["colonist"] in counts:
            counts[e["colonist"]] += 1
    return [f"{c}: {n} lines instead of {per_colonist}" for c, n in counts.items() if n != per_colonist]
