import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validate  # noqa: E402
import build_lessons as bl  # noqa: E402


def lesson(title, extra_ref):
    return {"title": title, "exercises": [
        {"type": "multipleChoice", "promptSr": "jabuka", "options": ["apple", "pear", "bread", "milk"], "correctIndex": 0, "vocabRefs": ["n1"]},
        {"type": "multipleChoice", "promptSr": "kruška", "options": ["pear", "apple", "cheese", "tea"], "correctIndex": 0, "vocabRefs": ["n2"]},
        {"type": "typing", "promptEn": "apple", "accepted": ["jabuka"], "vocabRefs": ["n1"]},
        {"type": "typing", "promptEn": "pear", "accepted": ["kruška"], "vocabRefs": ["n2"]},
        {"type": "wordBank", "promptEn": "I want an apple.", "tiles": ["želim", "jabuku", "jabuka", "hleb"], "accepted": ["Želim jabuku."], "vocabRefs": ["n1", extra_ref]},
        {"type": "listening", "audioText": "jedna kruška", "accepted": ["jedna kruška"], "vocabRefs": ["n2"]},
        {"type": "fillBlank", "sentence": "Želim ___. (I want a pear.)", "options": ["krušku", "kruška", "kruške"], "correctIndex": 0, "vocabRefs": ["n2"]},
        {"type": "typing", "promptEn": "I want a pear", "accepted": ["želim krušku"], "vocabRefs": ["n2"]},
    ]}


DRAFT = {"title": "Voće", "description": "Voće na pijaci",
         "vocab": [{"key": "n1", "sr": "jabuka", "en": ["apple"]}, {"key": "n2", "sr": "kruška", "en": ["pear"]}],
         "lessons": [lesson("Jabuke", "voc_zdravo"), lesson("Kruške", "voc_hvala")]}


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """Run against a copy of the real content so the repo isn't touched."""
    content = tmp_path / "content"
    shutil.copytree(validate.CONTENT, content)
    for mod in (validate, bl):
        monkeypatch.setattr(mod, "CONTENT", content)
    monkeypatch.setattr(bl, "SOURCES_DIR", tmp_path / "sources")
    return content


def test_assemble_assigns_ids_and_remaps_refs():
    unit = bl.assemble(DRAFT, "u02", {"voc_zdravo", "voc_hvala"})
    assert [v["id"] for v in unit["vocab"]] == ["voc_u02_01", "voc_u02_02"]
    first = unit["lessons"][0]["exercises"][0]
    assert first["id"] == "u02_l1_e01" and first["vocabRefs"] == ["voc_u02_01"]
    wb = unit["lessons"][0]["exercises"][4]
    assert wb["accepted"] == ["želim jabuku"] and "voc_zdravo" in wb["vocabRefs"]


def test_build_core_unit_end_to_end(sandbox):
    args = SimpleNamespace(kind="core", topic=None, focus="fruit", level="A1", lessons=2)
    brief = {"vocab": [], "grammar": [], "sources": [{"title": "Grammar", "url": "https://example.org/g"}]}
    entry = bl.build(args, research_fn=lambda *a: (brief, [{"title": "X", "url": "https://example.org/x"}]),
                     ask_fn=lambda prompt: json.dumps(DRAFT))
    assert entry["id"] == "u02" and entry["requiresUnit"] == "u01" and entry["kind"] == "core"
    assert (sandbox / "unit02.json").exists()
    course = json.loads((sandbox / "course.json").read_text())
    assert course["units"][-1]["id"] == "u02"
    src = (bl.SOURCES_DIR / "u02.md").read_text()
    assert "https://example.org/g" in src and "https://example.org/x" in src
    assert validate.validate_all() == []


def test_repair_round_fixes_bad_draft(sandbox):
    bad = json.loads(json.dumps(DRAFT))
    bad["lessons"][0]["exercises"][0]["correctIndex"] = 9
    calls = []

    def ask(prompt):
        calls.append(prompt)
        return json.dumps(bad if len(calls) == 1 else DRAFT)

    args = SimpleNamespace(kind="topic", topic="food", focus="fruit", level="A1", lessons=2)
    entry = bl.build(args, research_fn=lambda *a: ({}, []), ask_fn=ask)
    assert len(calls) == 2 and "bad correctIndex" in calls[1]
    assert entry["id"] == "t_food_2" and entry["topics"] == ["food"] and entry["file"] == "topic_food_2.json"


def test_validator_catches_cyrillic_and_missing_tile():
    unit = bl.assemble(DRAFT, "u09", {"voc_zdravo", "voc_hvala"})
    unit["lessons"][0]["exercises"][2]["accepted"] = ["јабука"]
    unit["lessons"][0]["exercises"][4]["tiles"] = ["želim", "hleb"]
    errs = validate.validate_unit(unit, {"voc_zdravo", "voc_hvala"}, set())
    assert any("Cyrillic" in e for e in errs) and any("not a tile" in e for e in errs)
