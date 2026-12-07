"""
Tests for the dialogue reply cleaner (dialogue_json.py), the prompt placeholders (story_llm) and
the reference channel's scoring through source logs (pipeline.provenance_distance).
"""

import json

import numpy as np
import pytest

import pipeline
import sipport
from dialogue_json import line_count_problems, parse_dialogue
from story_llm import colonist_names, fill_prompt_placeholders

BIOS = "Player's colony name: Test\n\nName: Yoko 'Stumpy' Price\nGender: female\n\nName: Norbert Moses\nGender: male\n"


class TestParseDialogue:
    def test_clean_reply_inside_fences(self):
        text = '```json\n[{"colonist": "Norbert Moses", "line": "[N], hi.", "reported": "r", "reply": "y", "sources": [2, 5]}]\n```'
        entries, problems = parse_dialogue(text)
        assert entries == [{"colonist": "Norbert Moses", "line": "[N], hi.", "reported": "r", "reply": "y", "sources": [2, 5]}]
        assert problems == []

    def test_unquoted_keys(self):
        text = '[\n  {\n    - colonist: "Norbert Moses",\n    - line: "[N], hi.",\n    - sources: [1]\n  }\n]'
        entries, problems = parse_dialogue(text)
        assert entries[0]["colonist"] == "Norbert Moses" and entries[0]["sources"] == [1]
        assert "without quotes" in problems[0]

    def test_keys_left_out_are_put_back_by_position(self):
        text = '[\n  {\n    : "Norbert Moses",\n    : "[N], hi.",\n    : "Norbert said hi.",\n    : "Hello.",\n    : [3]\n  }\n]'
        entries, problems = parse_dialogue(text)
        assert entries == [{"colonist": "Norbert Moses", "line": "[N], hi.", "reported": "Norbert said hi.",
                            "reply": "Hello.", "sources": [3]}]
        assert "by position" in problems[0]

    def test_misspelt_colonist_key_and_source_number_placeholder(self):
        text = '[{"kolonist": "Norbert Moses", "line": "[4], hi.", "sources": [[1], [4]]}]'
        entries, problems = parse_dialogue(text)
        assert entries[0]["colonist"] == "Norbert Moses"
        assert entries[0]["line"] == "[N], hi."
        assert entries[0]["sources"] == [1, 4]
        assert len(problems) == 2

    def test_entry_without_line_is_dropped(self):
        entries, problems = parse_dialogue('[{"colonist": "Norbert Moses"}, {"colonist": "Norbert Moses", "line": "[N], ok."}]')
        assert len(entries) == 1 and "dropped" in problems[0]

    def test_no_array_raises(self):
        with pytest.raises(ValueError):
            parse_dialogue("Sorry, I can't help with that.")

    def test_line_count_problems(self):
        entries = [{"colonist": "Norbert Moses"}] * 3
        assert line_count_problems(entries, ["Norbert Moses", "Yoko 'Stumpy' Price"], 3) == \
            ["Yoko 'Stumpy' Price: 0 lines instead of 3"]


class TestCleanDialogueReply:
    def test_reply_becomes_clean_json_array(self):
        reply = '[{"colonist": "Norbert Moses", "line": "[N], hi.", "sources": [1]}]'
        story, problems = sipport.clean_dialogue_reply(reply, BIOS)
        assert json.loads(story)[0]["line"] == "[N], hi."
        assert "Norbert Moses: 1 lines instead of 3" in problems

    def test_unreadable_reply_is_passed_on_unchanged(self):
        story, problems = sipport.clean_dialogue_reply("no array here", BIOS)
        assert story == "no array here"
        assert problems[0].startswith("dialogue reply not readable")


class TestPromptPlaceholders:
    def test_colonist_names(self):
        assert colonist_names(BIOS) == ["Yoko 'Stumpy' Price", "Norbert Moses"]

    def test_fill(self):
        out = fill_prompt_placeholders("Colonists: <<COLONISTS>>. Total <<LINE_COUNT>>.", BIOS)
        assert out == "Colonists: Yoko 'Stumpy' Price, Norbert Moses. Total 6."

    def test_prompt_without_placeholders_is_unchanged(self):
        assert fill_prompt_placeholders("plain prompt", BIOS) == "plain prompt"


class TestProvenanceDistance:
    EVENTS = ["Norbert hauling steel x25 to steel stool (building).", "The panther tore the rat with her left claw."]
    REFS = ["V._SL_Timestamp_1_ID_SD1x06_Actors_Norbert_FullInfo_Norbert said 'Stumpy, we need steel for that door.'",
            "V._SL_Timestamp_2_ID_SD1x07_Actors_Krystal_FullInfo_Krystal said 'Stumpy, I keep this rifle close.'"]

    def test_line_with_sources_takes_the_closest_source(self):
        own = np.full((2, 2), 0.9)
        sources = {"SD1x06": ["V._JOB_Timestamp_0_ID_J1_FullInfo_Norbert hauling steel x25 to steel door (building).",
                              "V._BL_Timestamp_0_ID_B1_FullInfo_A cassowary consuming grass."]}
        out, used = pipeline.provenance_distance(own, self.EVENTS, self.REFS, sources)
        assert used == 1
        # Column 0 comes from the sources: the steel door source is close to the steel stool event
        assert out[0, 0] < 0.5
        expected = min(pipeline.compute_ncd_distance_matrix_asymmetric([self.EVENTS[0]], [d])[0, 0]
                       for d in ["Norbert hauling steel x25 to steel door (building).", "A cassowary consuming grass."])
        assert out[0, 0] == pytest.approx(expected)
        # Column 1 has no sources: it keeps its own distance
        assert (out[:, 1] == 0.9).all()

    def test_no_sources_returns_the_matrix_unchanged(self):
        own = np.full((2, 2), 0.9)
        out, used = pipeline.provenance_distance(own, self.EVENTS, self.REFS, {})
        assert used == 0 and (out == own).all()

    def test_log_id(self):
        assert pipeline.log_id(self.REFS[0]) == "SD1x06"
        assert pipeline.log_id("no id here") is None


POOL = {
    "events": [
        {"full": "V._JOB_Timestamp_1_ID_J1_FullInfo_Norbert hauling steel x25 to steel stool (building).",
         "label": "Norbert hauling steel x25 to steel stool (building).[x1][V]"},
        {"full": "NV._BL_Timestamp_2_ID_B7_FullInfo_The panther tore the rat.",
         "label": "The panther tore the rat.[x2][NV]"},
    ],
    "memory": [
        {"full": "V._SL_Timestamp_0_ID_S40_FullInfo_Norbert said 'Stumpy, we need steel.'",
         "label": "Norbert said 'Stumpy, we need steel.'",
         "related": ["V._JOB_Timestamp_1_ID_J1_FullInfo_Norbert hauling steel x25 to steel stool (building)."],
         "sources": ["V._JOB_Timestamp_0_ID_J0_FullInfo_Norbert hauling steel x10 to steel door (building)."]},
        {"full": "V._SL_Timestamp_0_ID_S41_FullInfo_Krystal said 'Quiet day.'", "label": "Krystal said 'Quiet day.'"},
    ],
}


class TestPoolInput:
    def test_narrative_input(self):
        from pool_input import narrative_input
        assert narrative_input(POOL) == (
            "Norbert hauling steel x25 to steel stool (building).[x1][V]\n\nThe panther tore the rat.[x2][NV]"
            "\n\n### Said in the previous session ###\n"
            "- Norbert said 'Stumpy, we need steel.'\n"
            "  Related event this session: Norbert hauling steel x25 to steel stool (building).\n"
            "- Krystal said 'Quiet day.'")

    def test_dialogue_input(self):
        from pool_input import dialogue_input
        assert dialogue_input("The story. \n", POOL) == (
            "The story.\n\n### Source Logs ###\n"
            "[1] Norbert hauling steel x25 to steel stool (building).[x1][V]\n[2] The panther tore the rat.[x2][NV]"
            "\n\n### Said in the previous session ###\n"
            "[3] Norbert said 'Stumpy, we need steel.' (related source logs of this session: [1])\n"
            "[4] Krystal said 'Quiet day.' (related source logs of this session: none)")

    def test_no_memory_means_no_section(self):
        from pool_input import narrative_input
        assert "###" not in narrative_input({"events": POOL["events"], "memory": []})

    def test_resolve_sources(self):
        from pool_input import resolve_sources
        lines, bad = resolve_sources([2, 3, 4, 9], POOL)
        # An event gives its full line, a memory line its own sources (or itself without any)
        assert lines == [POOL["events"][1]["full"], POOL["memory"][0]["sources"][0], POOL["memory"][1]["full"]]
        assert bad == [9]

    def test_load_pool(self, tmp_path):
        from pool_input import is_pool_file, load_pool
        p = tmp_path / "final_pool.json"
        p.write_text(json.dumps({"events": POOL["events"]}), encoding="utf-8")
        assert load_pool(p) == {"events": POOL["events"], "memory": []}
        assert is_pool_file(str(p)) and not is_pool_file("sifting_channels_short_output.txt")
        p.write_text("[1, 2]", encoding="utf-8")
        with pytest.raises(ValueError):
            load_pool(p)

    def test_clean_reply_maps_cited_numbers_to_full_lines(self):
        reply = '[{"colonist": "Norbert Moses", "line": "[N], hi.", "sources": [1, 7]}]'
        story, problems = sipport.clean_dialogue_reply(reply, BIOS, POOL)
        entry = json.loads(story)[0]
        assert entry["cited"] == [1, 7]
        assert entry["sources"] == [POOL["events"][0]["full"]]
        assert "entry 1: source numbers out of range [7], ignored" in problems


class TestLoadProvenance:
    def test_json_lines_later_line_wins(self, tmp_path):
        p = tmp_path / "dialogue_provenance.jsonl"
        p.write_text('{"id": "S40", "sources": ["a"]}\n\n{"id": "S41", "sources": ["b", ""]}\n'
                     '{"id": "S40", "sources": ["c"]}\n', encoding="utf-8")
        assert pipeline.load_provenance(p) == {"S40": ["c"], "S41": ["b"]}

    def test_single_line_file(self, tmp_path):
        p = tmp_path / "dialogue_provenance.jsonl"
        p.write_text('{"id": "S40", "sources": ["a"]}\n', encoding="utf-8")
        assert pipeline.load_provenance(p) == {"S40": ["a"]}

    def test_one_json_object(self, tmp_path):
        p = tmp_path / "provenance.json"
        p.write_text('{"SD1x06": ["a", "b"]}', encoding="utf-8")
        assert pipeline.load_provenance(p) == {"SD1x06": ["a", "b"]}


class TestFilteredCandidates:
    def test_selection_skips_infinite_pairs(self):
        from log_selection import select_final_dialogue_channel_pool
        state = {"unique_logs": ["e0", "e1"], "short_to_full": {"e0": "E0", "e1": "E1"},
                 "r_unique_logs": ["r0"], "r_short_to_full": {"r0": "R0"},
                 "distance_matrix": np.array([[np.inf], [0.4]])}
        pairs = select_final_dialogue_channel_pool(state, target_number_of_pairs=2)["selected_pairs"]
        assert [p["event_log_short"] for p in pairs] == ["e1"]

    def test_non_representatives_cannot_be_paired(self, tmp_path):
        # Two near-identical hauling events and one different event: at 0.5 the haulers are one cluster
        events = tmp_path / "events.txt"
        events.write_text("\n".join([
            "V._JOB_Timestamp_1_Location_(1, 0, 1)_ID_J1_Actors_Norbert_FullInfo_Norbert hauling steel x25 to steel stool (building).",
            "V._JOB_Timestamp_2_Location_(1, 0, 1)_ID_J2_Actors_Norbert_FullInfo_Norbert hauling steel x24 to steel stool (building).",
            "NV._BL_Timestamp_3_Location_(1, 0, 1)_ID_B3_Actors_Panther_FullInfo_The panther tore the rat with her left claw.",
        ]) + "\n", encoding="utf-8")
        ref = tmp_path / "dialogue.txt"
        ref.write_text("V._SL_Timestamp_4_Location_(1, 0, 1)_ID_S40_Actors_Norbert, Yoko_FullInfo_"
                       "Norbert said 'Stumpy, we need steel for that stool.'\n", encoding="utf-8")
        every = pipeline.run_preprocessing_reference_channel(str(events), reference_log_path=str(ref))
        filtered = pipeline.run_preprocessing_reference_channel(str(events), reference_log_path=str(ref),
                                                                candidate_threshold=0.5)
        assert every["candidate_count"] == 3 and np.isfinite(every["distance_matrix"]).all()
        assert filtered["candidate_count"] == 2
        blocked = ~np.isfinite(filtered["distance_matrix"][:, 0])
        assert blocked.sum() == 1
        assert "hauling" in filtered["unique_logs"][int(np.flatnonzero(blocked)[0])]
