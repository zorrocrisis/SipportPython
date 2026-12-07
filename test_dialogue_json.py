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
