# Sifting and Support Framework

A compression-based log analysis, hierarchical clustering, and LLM narrative generation framework. This repository processes raw game logs using Normalized Compression Distance (NCD), builds hierarchical dendrograms, selects representative log subsets via configurable tree-traversal strategies, and generates stories or dialogue using an LLM.

---

## Table of Contents

- [Overview](#overview)
- [Repository Structure & Key Modules](#repository-structure--key-modules)
- [Configuration & Settings (`config.py`)](#configuration--settings-configpy)
  - [Game Host Integration (`RUNNING_WITHIN_GAME`)](#game-host-integration-running_within_game)
  - [Pre-configured Example Scenarios](#pre-configured-example-scenarios)
- [Environment Setup & API Key](#environment-setup--api-key)
- [Configuring the LLM (`story_llm.py`)](#configuring-the-llm-story_llmpy)
  - [Provider & Model (`models/`)](#provider--model-models)
  - [Prompts & Generation Modes (`prompts/`)](#prompts--generation-modes-prompts)
- [Core Pipeline & Main Python Functions](#core-pipeline--main-python-functions)
  - [1. Preprocessing (`pipeline.py`)](#1-preprocessing-pipelinepy)
  - [2. Log Selection & Tree Traversal (`log_selection.py`)](#2-log-selection--tree-traversal-log_selectionpy)
  - [3. LLM Narrative Generation (`story_llm.py`)](#3-llm-narrative-generation-story_llmpy)
  - [4. Dashboard & Server (`dashboard.py` & `server.py`)](#4-dashboard--server-dashboardpy--serverpy)
- [Entry Point (`sipport.py`)](#entry-point-sipportpy)
  - [Interactive Dashboard](#interactive-dashboard)
  - [Headless CLI Modes](#headless-cli-modes)
  - [Run Logging](#run-logging)
- [Building an Isolated Executable with PyInstaller](#building-an-isolated-executable-with-pyinstaller)
- [Tests](#tests)
- [Experiments & Corpus](#experiments--corpus)

---

## Overview

The **Log Dendrogram Explorer** provides both an interactive web dashboard and a headless CLI framework for analyzing log data. It uses string compression algorithms (zlib Deflate) to measure information-theoretic similarity between log entries without relying on domain-specific parsers.

Key capabilities:
- **NCD Distance Calculation**: Computes pairwise Normalized Compression Distance across log entries.
- **Hierarchical Clustering**: Constructs a canonical dendrogram tree using average linkage.
- **Dynamic Tree Zooming**: Collapses subtrees below an NCD threshold using medoid-based representative selection.
- **Traversal Strategies**: Selects representative log pools via random walk or least-frequent branch descent.
- **Reference Sifting Channel**: Pairs events from the current session with past dialogue lines by NCD, so the pool can continue earlier threads.
- **LLM Narrative Synthesis**: Transforms selected log pools, character bios and an optional cast block into stories or character dialogue.

---

## Repository Structure & Key Modules

| Module / File | Description |
| :--- | :--- |
| `sipport.py` | Central entry point: interactive dashboard and the headless JSON CLI modes called by the C# mod. |
| `sipport.spec` | PyInstaller spec file for bundling the framework into a standalone binary (`dist/sipport/`). |
| `config.py` | Static configuration: `RUNNING_WITHIN_GAME` flag, NCD thresholds (`INITIAL_NCD_THRESHOLD = 0.5`), `MAX_LOG_LINES`, example scenario paths, CSS styling, and backup story fallbacks. |
| `compression_algorithms.py` | Compression wrappers (`zlib` Deflate) returning compressed payload sizes in bytes. |
| `ncd_data.py` | In-memory NCD calculations, log line normalization, deduplication, and timestamp extraction. |
| `tree_utils.py` | Structural tree operations: node depth assignment, subtree frequency aggregation, medoid calculation, and NCD threshold collapsing. |
| `traversal_strategies.py` | Branch selection algorithms (`Random` vs. `Least Frequent` branch descent). |
| `pipeline.py` | End-to-end preprocessing (log ingestion -> NCD matrix -> SciPy linkage tree), plus the reference-channel variant. |
| `log_selection.py` | Headless log selection, the reference-channel pool, and chronological reordering of selected log pools. |
| `story_llm.py` | LLM client (OpenAI-compatible chat completions, with retries) and prompt loading. |
| `prompts/` | System prompts, one file per generation mode (`narrative.txt`, `dialogue.txt`, `dialogue_from_narrative.txt`). |
| `models/` | `provider_URL.txt` (endpoint) and `model_URL.txt` (model id). |
| `dashboard.py` | Panel UI construction and Plotly dendrogram visualization callbacks. |
| `dendrogram_plot.py` | Custom Plotly dendrogram renderer with zoom bounds and red traversal path highlighting. |
| `server.py` | Local web server launcher for Panel with port detection and auto-shutdown logic. |
| `build_backup_page.py` | Writes `backup_story.html`, a self-contained fallback page showing `config.BACKUP_STORY_*`. Rerun after editing the backup story. |
| `run_metrics.jsonl` | Append-only record of every `sipport.py` run (see [Run Logging](#run-logging)). |
| `Test Scenarios/` | Sample logs, bios and cast blocks for local runs. |
| `test_*.py` | Unit tests for the CLI, tree utilities and dendrogram plot. |
| `experiments/` | Offline experiments (pilot studies, corpus generation and validation). See `experiments/README.md`. |
| `corpus/` | Recorded sessions for the two-channel sifting study. See `corpus/README.md`. |

---

## Configuration & Settings (`config.py`)

### Game Host Integration (`RUNNING_WITHIN_GAME`)

`config.py` includes a hard-coded flag that controls whether the framework is operating as an embedded module within an external game host process (e.g., the C# RimWorld mod):

```python
# In config.py:
RUNNING_WITHIN_GAME = False  # Set to True when running inside the game enabler (C# host process)
```

- **Set to `True`**: when the Python code or compiled `.exe` is called from within the game or a C# host process that passes input paths over stdin.
- **Set to `False`** (current default): when running standalone, during local CLI debugging, or outside the game.

Explicit path arguments (`--full-log`, `--bios-log`, ...) override both, so the mod can pass paths directly regardless of this flag.

### Pre-configured Example Scenarios

`config.py` also defines default input file paths (`FULL_LOG_FILE`, `CHARACTERS_BIOS_LOG_FILE`) that point to sample datasets in `Test Scenarios/`. They are used when no paths are passed, so the pipeline can be run without supplying custom log files. The active pair is `demo_all_events_complete.txt` with `demo_all_events_charactersbios.txt`, whose bios match the log's colonists; other scenarios are kept commented out for quick swapping. The dashboard reads the bios file at start-up and stops with an error if it is missing.

---

## Environment Setup & API Key

The LLM client (`story_llm.py`) reads its API key from the `GEMINI_API_KEY` environment variable. Set it in your terminal before running:

#### Windows (PowerShell)
```powershell
$env:GEMINI_API_KEY = "your-api-key-here"
python sipport.py
```

#### Windows (Command Prompt)
```cmd
set GEMINI_API_KEY=your-api-key-here
python sipport.py
```

#### Linux / macOS (Bash / Zsh)
```bash
export GEMINI_API_KEY="your-api-key-here"
python sipport.py
```

*Note: if `GEMINI_API_KEY` is not set, `story_llm.py` raises a `RuntimeError` on generation requests. Headless modes report it in the JSON `error` field instead of crashing.*

---

## Configuring the LLM (`story_llm.py`)

### Provider & Model (`models/`)

The endpoint and model are read from two plain text files, so they can be changed without editing code or rebuilding the executable:

| File | Content (current) |
| :--- | :--- |
| `models/provider_URL.txt` | `https://generativelanguage.googleapis.com/v1beta/openai/chat/completions` |
| `models/model_URL.txt` | `gemini-3.5-flash-lite` |

Any OpenAI-compatible chat-completions endpoint works (OpenRouter, a local LM Studio / Ollama / vLLM server, ...): put its URL in `provider_URL.txt` and the model id in `model_URL.txt`.

The `models` folder is searched in this order:
1. The folder in the `MODELS_DIR` environment variable, if set.
2. When running as the PyInstaller executable: a `models/` folder next to the `.exe` (editable without rebuilding), then the copy bundled inside it.
3. `models/` next to `story_llm.py`.

Temporary server errors (429, 500, 502, 503, 504) are retried with backoff, capped at 15 seconds of waiting in total. The request timeout is `REQUEST_TIMEOUT_SECONDS = 120`.

### Prompts & Generation Modes (`prompts/`)

Each generation mode loads its system prompt from `prompts/<mode>.txt`; edit those files to change the output style, formatting or constraints. The prompts folder is searched the same way as `models/`, with `STORY_PROMPTS_DIR` as the override.

1. **Narrative from logs (`mode="narrative"`)**: turns the selected log events and character bios into a prose chronicle.
2. **Dialogue from logs (`mode="dialogue"`)**: turns the selected log events and character bios directly into character dialogue.
3. **Dialogue from narrative (`mode="dialogue_from_narrative"`)**: converts a previously generated narrative into character dialogue (JSON lines with `colonist`, `line`, `reported`, `reply`, `sources`). `sipport.py` cleans the reply before printing it (`dialogue_json.py`): it repairs the format errors seen so far (unquoted or missing keys, a misspelt `colonist` key, a source number in place of `[N]`), and reports each repair, plus any colonist without 3 lines, in `dialogue_problems`.

A prompt may contain two placeholders, filled from the bios before the call (`story_llm.fill_prompt_placeholders`): `<<COLONISTS>>` (the colonists' full names) and `<<LINE_COUNT>>` (3 lines for each).

**The final pool file (`final_pool.json`, `pool_input.py`).** `--final-log-pool` takes either the older text pool (one formatted log line per line) or a JSON file with this session's events and the memory:

```json
{"events": [{"full": "<full log line>", "label": "Norbert hauling steel x25 to steel stool (building).[x1][V]"}],
 "memory": [{"full": "<full dialogue log line>", "label": "Norbert said '...'",
             "related": ["<full line of an event in events>"], "sources": ["<full log line>"]}]}
```

`memory` holds the earlier dialogue lines the reference channel picked, each with the events it was paired with (`related`) and, optionally, the logs it was itself written from (`sources`). From it, `generate_from_logs` builds the narrative input (the event labels, then a `### Said in the previous session ###` section with each memory line and its related events), and `generate_from_narrative` builds the dialogue input (the narrative, then `### Source Logs ###` with the events numbered `[1]..[n]` and the memory section numbered on, with the numbers of each line's related events). The dialogue's cited numbers are then mapped back: each entry's `cited` keeps the numbers and `sources` becomes the full log lines (a cited memory line stands for its own `sources`, if it has any). These are the same inputs as the `*_memory` corpus conditions (checked byte for byte on C03).

All modes accept an optional **cast block**: a list of the other characters appearing in the events (raiders, visitors, tamed animals, ...), built by the C# mod, so the LLM knows who they are.

---

## Core Pipeline & Main Python Functions

You can import and call the framework's core modules directly in your own Python scripts.

### 1. Preprocessing (`pipeline.py`)
Loads raw log files, deduplicates entries, computes the NCD pairwise distance matrix, and builds the canonical hierarchical clustering tree.

```python
import pipeline

# Run preprocessing pipeline
pipeline_state = pipeline.run_preprocessing(
    full_log="Test Scenarios/demo_all_events_complete.txt",
    seed=42
)

# Inspect output dictionary
unique_logs = pipeline_state["unique_logs"]
distance_matrix = pipeline_state["distance_matrix"]
root_0 = pipeline_state["root_0"]  # Canonical SciPy ClusterNode tree
```

`pipeline.run_preprocessing_reference_channel(full_log, reference_log_path, seed)` does the same with a file of past dialogue lines, for the reference channel.

### 2. Log Selection & Tree Traversal (`log_selection.py`)
Zooms into the canonical tree at a given NCD threshold and applies traversal strategies to pick a representative log pool.

```python
from log_selection import select_final_log_pool

selection = select_final_log_pool(
    pipeline_state=pipeline_state,
    ncd_threshold=0.5,        # Merge logs below this NCD similarity distance
    control="fixed_depth",    # Options: "fixed_depth" or "target_count"
    strategy="random",        # Options: "random" or "least_frequent"
    depth=1,                  # Traversal depth
    target_count=2,           # Desired log pool size (if control="target_count")
    seed=42
)

print("Selected Log Pool:", selection["final_log_pool_short"])
```

`select_final_dialogue_channel_pool(pipeline_state, target_number_of_pairs)` selects the reference channel's event-dialogue pairs from the state built by `run_preprocessing_reference_channel`.

### 3. LLM Narrative Generation (`story_llm.py`)
Sends selected logs and character bios to the LLM using one of the three prompt modes.

```python
from story_llm import generate_story_llm

bios_text = "Name: Ava 'Farmer' Smith..."
log_descriptions = "Colonist Ava planted crops.[x5][NV]\nA meteor shower struck the base.[x1][V]"
cast_block = "- Gallo: hostile human, from faction Red Hand, male, dead"  # optional

# Mode 1: Generate narrative story from log pool
narrative = generate_story_llm(
    characters_bios=bios_text,
    supporting_content=log_descriptions,
    mode="narrative",
    cast_block=cast_block
)

# Mode 2: Generate dialogue directly from log pool
dialogue = generate_story_llm(
    characters_bios=bios_text,
    supporting_content=log_descriptions,
    mode="dialogue"
)

# Mode 3: Generate dialogue from an existing narrative
dialogue_from_story = generate_story_llm(
    characters_bios=bios_text,
    supporting_content=narrative,  # Pass the generated narrative as input
    mode="dialogue_from_narrative"
)

# return_usage=True returns (text, usage) with token counts and the model id
```

### 4. Dashboard & Server (`dashboard.py` & `server.py`)
Builds the Panel UI layout and serves it locally.

```python
from dashboard import build_dashboard
import server

dashboard = build_dashboard(pipeline_state)
server.serve_dashboard(dashboard, title="Log Dendrogram Explorer")
```

---

## Entry Point (`sipport.py`)

### Interactive Dashboard

```bash
python sipport.py
```
*(or explicitly: `python sipport.py demo`)*

This command:
1. Runs log preprocessing.
2. Constructs the interactive Panel dashboard with dynamic Plotly dendrograms.
3. Opens a browser window showing the interactive controls (NCD slider, depth selector, strategy options, and story generator).

### Headless CLI Modes

The headless modes are called by the C# RimWorld mod. Each prints one line of JSON to stdout, with no browser window.

| Mode | What it does | Main arguments |
| :--- | :--- | :--- |
| `preprocess` | Loads the logs and builds the clustering tree. | `--full-log`, `--bios-log` |
| `select` | Preprocessing, then selects a final log pool. | `--ncd-threshold`, `--control`, `--strategy`, `--depth`, `--target-count`, `--seed` |
| `reference_sifting_channel` | Preprocessing with past dialogue, then selects event-dialogue pairs for the reference channel. With `--provenance-path`, a dialogue line listed there is scored through its source logs (the smallest NCD from any of them to the event) instead of its own text. With `--candidate-threshold` (the mod passes 0.5), only the anomaly channel's cluster representatives at that NCD threshold may be paired, so near-duplicate events collapse into one candidate (the corpus's `filtered` conditions). | `--full-log`, `--reference-log-path`, `--target-reference-channel-count`, `--provenance-path`, `--candidate-threshold` |
| `generate_from_logs` | Calls the LLM on an already-selected log pool (no preprocessing, no scipy/numpy import). | `--final-log-pool`, `--bios-log`, `--generation-mode`, `--cast-block-path` |
| `generate_from_narrative` | Calls the LLM on an already-generated narrative. With a `final_pool.json` as `--final-log-pool`, the pool is added as numbered source logs and the cited numbers are mapped to full log lines. | `--input-narrative-path`, `--bios-log`, `--generation-mode`, `--cast-block-path`, `--final-log-pool` |

```bash
# Preprocessing only
python sipport.py preprocess --full-log "logs.txt" --bios-log "bios.txt"

# Selection
python sipport.py select --full-log "logs.txt" --bios-log "bios.txt" --ncd-threshold 0.5 --control fixed_depth --strategy random

# Reference channel: pair this session's events with past dialogue lines
python sipport.py reference_sifting_channel --full-log "logs.txt" --reference-log-path "dialogue_logs.txt" --target-reference-channel-count 6

# The same, scoring each dialogue line through its source logs. The file is JSON Lines, one
# {"id": "<dialogue _ID_>", "sources": ["<full source log line>", ...]} per spoken line (what the mod appends),
# or one JSON object {"<dialogue _ID_>": [...]}
python sipport.py reference_sifting_channel --full-log "logs.txt" --reference-log-path "dialogue_logs.txt" --target-reference-channel-count 6 --provenance-path "dialogue_provenance.jsonl"

# Narrative from a pre-selected log pool, with a cast block
python sipport.py generate_from_logs --final-log-pool "selected_logs.txt" --bios-log "bios.txt" --generation-mode narrative --cast-block-path "cast_block.txt"

# Dialogue from a generated narrative
python sipport.py generate_from_narrative --input-narrative-path "narrative.txt" --bios-log "bios.txt" --generation-mode dialogue_from_narrative

# Narrative and dialogue from the final pool (memory section, numbered source logs, sources as full lines)
python sipport.py generate_from_logs --final-log-pool "final_pool.json" --bios-log "bios.txt" --generation-mode narrative
python sipport.py generate_from_narrative --input-narrative-path "narrative.txt" --final-log-pool "final_pool.json" --bios-log "bios.txt" --generation-mode dialogue_from_narrative
```

`select` and `generate_*` are separate on purpose: preprocessing is cheap and deterministic, while LLM calls are paid and variable, so the mod can select once and generate several times from the same pool.

### Run Logging

- Every run appends one JSON record to `run_metrics.jsonl` (relative to the working directory; the mod runs the exe from its own folder): mode, paths, durations, success or error, and token usage for generation.
- Generation modes also overwrite `PythonLogging_generate_<mode>.txt` next to the bios file with the last result, for quick debugging.

---

## Building an Isolated Executable with PyInstaller

To bundle the framework into a standalone binary that can be called by an external application (such as the C# mod) without a Python environment, run in the repository root:

```bash
python -m PyInstaller sipport.spec
```

### Output
- Executable location: `dist/sipport/sipport.exe` (Windows) or `dist/sipport/sipport` (Linux/macOS).
- `prompts/` and `models/` are bundled inside. A `prompts/` or `models/` folder placed next to the executable takes precedence, so prompts and the model can be changed without rebuilding.
- The packages used only by the offline experiments (torch, transformers, sentence-transformers, sklearn, ...) are excluded from the build.

---

## Tests

```bash
python -m pytest test_sipport_cli.py test_tree_utils.py test_dendrogram_plot.py experiments/tests
```

---

## Experiments & Corpus

- `experiments/`: offline studies of the two sifting channels (pilot analyses, corpus generation with `python -m experiments.corpus_generate`, validation with `python -m experiments.corpus_validate`). See `experiments/README.md`.
- `corpus/`: the recording protocol and recorded sessions for the study. See `corpus/README.md`.
