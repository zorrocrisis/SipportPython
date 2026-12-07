"""
pipeline.py
-----------
The log-processing + hierarchical-clustering pipeline, decoupled from
the Panel dashboard. This module does NOT import panel/plotly, so it's
safe (and fast) to call from a headless context -- e.g. the C# RimWorld
mod invoking `python sipport.py preprocess` just to get the
deduplicated logs back, with no browser window ever opening.

Call run_preprocessing() to get everything the dashboard (or a headless
caller) needs; pass its result into dashboard.build_dashboard() for the
full UI.
"""

import re

from scipy.cluster.hierarchy import linkage, to_tree
from scipy.spatial.distance import squareform

import config
from ncd_data import build_earliest_full_log_index, compute_ncd_distance_matrix, compute_ncd_distance_matrix_asymmetric, extract_descriptions, load_character_bios, load_unique_logs, log_dictionary_ids, temporal_sort_key
from tree_utils import build_zoomed_view


def resolve_input_paths(need_bios=True):
    """
    Decide where to read logs/bios from:
      - config.RUNNING_WITHIN_GAME=True: paths sent over stdin by the
        game (see config.get_input_paths).
      - otherwise: the hardcoded case-study file paths in config.py.
    """
    log_path, bios_path = None, None

    if config.RUNNING_WITHIN_GAME:
        log_path = config.get_input_log_path()
        if(not need_bios):
            return log_path, None
        else:
            bios_path = config.get_input_bios_path()
            return log_path, bios_path
        
    else:
        return config.FULL_LOG_FILE, config.CHARACTERS_BIOS_LOG_FILE


def run_preprocessing(full_log=None, seed=42):
    """
    Load + deduplicate the logs, compute the full NCD distance matrix,
    and build the ONE canonical hierarchical-clustering tree. This is
    the expensive, one-time part of the pipeline -- run it once and
    reuse the result (e.g. across dashboard redraws, or just once for a
    headless preprocess call).

    Parameters
    ----------
    full_log : str or None
        File path to use for the full log. If omitted (None), it is
        resolved via resolve_input_paths() instead (explicit paths are
        all-or-nothing, since mixing resolved + provided paths could
        silently pair mismatched files).
    ncd_threshold : float or None
        Initial NCD "zoom" threshold for the returned view_data.
        Defaults to config.INITIAL_NCD_THRESHOLD.

    Returns
    -------
    dict with keys:
        full_log: the resolved paths used
        log_dict : dict[str, str]                    (full log -> short log text; many-to-one)
        short_to_full : dict[str, str]                (short log -> its earliest matching full log text)
        unique_logs : list[str]
        counts : OrderedDict[str, int]
        visibility : OrderedDict[str, str]            ("V" or "NV" per unique log)
        log_to_temporal_key : dict[str, float]        (real timestamp, or +inf)
        log_to_temporal_index : dict[str, int]        (file-order fallback)
        distance_matrix : np.ndarray, shape (n, n)
        Z_0 : linkage matrix
        root_0 : ClusterNode                          (the ONE canonical tree)
        view_data : dict                              (see tree_utils.build_zoomed_view)
    """

    ncd_threshold = config.INITIAL_NCD_THRESHOLD

    short_log = extract_descriptions(full_log)

    log_dict = log_dictionary_ids(short_log, full_log)
    unique_logs, counts, visibility = load_unique_logs(full_log, log_dict, max_lines=config.MAX_LOG_LINES)

    # For each unique (short) log, find its chronologically-earliest
    # matching full-length log line -- in ONE pass over log_dict, not
    # one pass per unique log (see ncd_data.build_earliest_full_log_index
    # for why that distinction matters at real game-log scale). This
    # serves double duty:
    #   - log_to_temporal_key: sort key for reordering a selected log
    #     pool back into the order events actually happened.
    #   - short_to_full: which REAL full-length log line to display for
    #     a given short log (dashboard.py / log_selection.py use this
    #     instead of indexing log_dict directly, since log_dict is now
    #     keyed the other way around -- full_log -> short_log -- and is
    #     many-to-one, so there's no single "the" full text to look up
    #     by short text without picking one; we pick the earliest).
    short_to_full = build_earliest_full_log_index(log_dict)
    log_to_temporal_key = {log: temporal_sort_key(short_to_full[log]) for log in unique_logs}
    log_to_temporal_index = {log: idx for idx, log in enumerate(unique_logs)}

    # Full NCD distance matrix + ONE canonical tree, computed once.
    # Any "zoom" over this tree (see tree_utils.build_zoomed_view /
    # collapse_tree_at_threshold) never rebuilds it.
    distance_matrix = compute_ncd_distance_matrix(unique_logs)  # square (n x n)
    distances = squareform(distance_matrix)                     # condensed
    Z_0 = linkage(distances, method="average")
    root_0 = to_tree(Z_0)

    view_data = build_zoomed_view(
        root_0, unique_logs, counts, distance_matrix,
        threshold=ncd_threshold, log_dict=log_dict,
        seed=seed
    )

    return {
        "full_log": full_log,
        "short_log": short_log,
        "log_dict": log_dict,
        "short_to_full": short_to_full,
        "counts": counts,
        "unique_logs": unique_logs,
        "visibility": visibility,
        "log_to_temporal_key": log_to_temporal_key,
        "log_to_temporal_index": log_to_temporal_index,
        "distance_matrix": distance_matrix,
        "Z_0": Z_0,
        "root_0": root_0,
        "view_data": view_data
    }

def run_preprocessing_reference_channel(full_log=None, reference_log_path=None, seed=42, provenance_path=None,
                                        candidate_threshold=None):
    """
    Load + deduplicate the logs, compute the full NCD distance matrix,
    and build the ONE canonical hierarchical-clustering tree. This is
    the expensive, one-time part of the pipeline -- run it once and
    reuse the result (e.g. across dashboard redraws, or just once for a
    headless preprocess call).

    Parameters
    ----------
    full_log : str or None
        File path to use for the full log. If omitted (None), it is
        resolved via resolve_input_paths() instead (explicit paths are
        all-or-nothing, since mixing resolved + provided paths could
        silently pair mismatched files).
    ncd_threshold : float or None
        Initial NCD "zoom" threshold for the returned view_data.
        Defaults to config.INITIAL_NCD_THRESHOLD.

    Returns
    -------
    dict with keys:
        full_log: the resolved paths used
        log_dict : dict[str, str]                    (full log -> short log text; many-to-one)
        short_to_full : dict[str, str]                (short log -> its earliest matching full log text)
        unique_logs : list[str]
        counts : OrderedDict[str, int]
        visibility : OrderedDict[str, str]            ("V" or "NV" per unique log)
        log_to_temporal_key : dict[str, float]        (real timestamp, or +inf)
        log_to_temporal_index : dict[str, int]        (file-order fallback)
        distance_matrix : np.ndarray, shape (n, n)
        Z_0 : linkage matrix
        root_0 : ClusterNode                          (the ONE canonical tree)
        view_data : dict                              (see tree_utils.build_zoomed_view)
    """

    ncd_threshold = config.INITIAL_NCD_THRESHOLD

    short_log = extract_descriptions(full_log)
    r_short_log = extract_descriptions(reference_log_path)

    log_dict = log_dictionary_ids(short_log, full_log)
    r_log_dict = log_dictionary_ids(r_short_log, reference_log_path)

    unique_logs, counts, visibility = load_unique_logs(full_log, log_dict, max_lines=config.MAX_LOG_LINES)

    r_unique_logs, r_counts, r_visibility = load_unique_logs(reference_log_path, r_log_dict, max_lines=config.MAX_LOG_LINES)

    # For each unique (short) log, find its chronologically-earliest
    # matching full-length log line -- in ONE pass over log_dict, not
    # one pass per unique log (see ncd_data.build_earliest_full_log_index
    # for why that distinction matters at real game-log scale). This
    # serves double duty:
    #   - log_to_temporal_key: sort key for reordering a selected log
    #     pool back into the order events actually happened.
    #   - short_to_full: which REAL full-length log line to display for
    #     a given short log (dashboard.py / log_selection.py use this
    #     instead of indexing log_dict directly, since log_dict is now
    #     keyed the other way around -- full_log -> short_log -- and is
    #     many-to-one, so there's no single "the" full text to look up
    #     by short text without picking one; we pick the earliest).
    short_to_full = build_earliest_full_log_index(log_dict)
    log_to_temporal_key = {log: temporal_sort_key(short_to_full[log]) for log in unique_logs}
    log_to_temporal_index = {log: idx for idx, log in enumerate(unique_logs)}

    r_short_to_full = build_earliest_full_log_index(r_log_dict)
    r_log_to_temporal_key = {log: temporal_sort_key(r_short_to_full[log]) for log in r_unique_logs}
    r_log_to_temporal_index = {log: idx for idx, log in enumerate(r_unique_logs)}

    # Full NCD distance matrix
    # Any "zoom" over this tree (see tree_utils.build_zoomed_view /
    # collapse_tree_at_threshold) never rebuilds it.
    distance_matrix = compute_ncd_distance_matrix_asymmetric(unique_logs, r_unique_logs)  # square (n x m)

    # With provenance, a dialogue line is scored through the source logs it was written from
    lines_with_sources = 0
    if provenance_path:
        distance_matrix, lines_with_sources = provenance_distance(
            distance_matrix, unique_logs, [r_short_to_full[r] for r in r_unique_logs],
            load_provenance(provenance_path))

    # Filtered candidates: only the anomaly channel's cluster representatives may be paired
    candidates = None
    if candidate_threshold is not None:
        candidates = cluster_representatives(full_log, candidate_threshold, seed=seed)
        if list(candidates["unique_logs"]) != list(unique_logs):
            raise RuntimeError("the anomaly channel's unique logs differ from the reference channel's")
        keep = set(candidates["representatives"])
        distance_matrix = distance_matrix.copy()
        for i, log in enumerate(unique_logs):
            if log not in keep:
                distance_matrix[i, :] = float("inf")

    return {
        "full_log": full_log,
        "short_log": short_log,
        "log_dict": log_dict,
        "short_to_full": short_to_full,
        "counts": counts,
        "unique_logs": unique_logs,
        "visibility": visibility,
        "log_to_temporal_key": log_to_temporal_key,
        "log_to_temporal_index": log_to_temporal_index,
        "distance_matrix": distance_matrix,
        "reference_log_path": reference_log_path,
        "r_short_log": r_short_log,
        "r_log_dict": r_log_dict,
        "r_short_to_full": r_short_to_full,
        "r_counts": r_counts,
        "r_unique_logs": r_unique_logs,
        "r_visibility": r_visibility,
        "r_log_to_temporal_key": r_log_to_temporal_key,
        "r_log_to_temporal_index": r_log_to_temporal_index,
        "provenance_path": provenance_path,
        "reference_lines_with_sources": lines_with_sources,
        "candidate_threshold": candidate_threshold,
        "candidate_count": len(candidates["representatives"]) if candidates else len(unique_logs),
    }


def cluster_representatives(full_log, threshold, seed=42):
    """
    The anomaly channel's cluster representatives at an NCD threshold: run_preprocessing's tree cut at
    `threshold`, each cluster standing as the log the anomaly channel itself shows for it
    (tree_utils.build_zoomed_view, same seed). Returns {"unique_logs", "representatives"}.
    Same rule as the corpus's "filtered" CC candidates (experiments/common/context.py).
    """
    state = run_preprocessing(full_log, seed=seed)
    view = build_zoomed_view(state["root_0"], state["unique_logs"], state["counts"], state["distance_matrix"],
                             threshold=threshold, log_dict=state["log_dict"], seed=seed)
    return {"unique_logs": state["unique_logs"], "representatives": list(view["unique_logs_after_filtering"])}


def log_id(full_line):
    """The _ID_ of a full log line (e.g. "SD1x06"), or None."""
    m = re.search(r"_ID_(.+?)_", full_line)
    return m.group(1) if m else None


def load_provenance(path):
    """
    A provenance file: the event logs each spoken dialogue line was written from, as
      - JSON Lines, one {"id": "<dialogue line _ID_>", "sources": [full source log lines]} per line
        (what the C# mod appends when a line is spoken; a later line for the same id wins), or
      - one JSON object {"<dialogue line _ID_>": [full source log lines]}.
    """
    import json
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict) or "id" in data:
        data = {}
        for row in text.splitlines():
            row = row.strip()
            if not row:
                continue
            try:
                item = json.loads(row)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict) and item.get("id") and isinstance(item.get("sources"), list):
                data[str(item["id"])] = item["sources"]
    return {str(k): [s for s in v if isinstance(s, str) and s.strip()]
            for k, v in data.items() if isinstance(v, list)}


def provenance_distance(own_matrix, unique_logs, reference_full_lines, sources_by_id):
    """
    The (events x reference lines) distance matrix with each reference line that has sources scored
    through them: the smallest NCD from any of its source logs to the event. A line without sources
    (or not in the provenance file) keeps its own distance. Returns (matrix, lines with sources).
    """
    def description(line):
        m = re.search(r"FullInfo_\s*(.*)", line)
        return m.group(1).strip() if m else line.strip()

    per_line = [[description(s) for s in sources_by_id.get(log_id(full) or "", [])] for full in reference_full_lines]
    descs = sorted({d for ds in per_line for d in ds})
    if not descs:
        return own_matrix, 0
    to_sources = compute_ncd_distance_matrix_asymmetric(unique_logs, descs)   # (events x sources)
    col = {d: i for i, d in enumerate(descs)}
    out = own_matrix.copy()
    used = 0
    for j, ds in enumerate(per_line):
        if ds:
            out[:, j] = to_sources[:, [col[d] for d in ds]].min(axis=1)
            used += 1
    return out, used