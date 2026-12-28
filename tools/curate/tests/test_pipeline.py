import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from translit import to_latin, fold, has_cyrillic  # noqa: E402
from youtube import Segment, Transcript, Video, parse_duration  # noqa: E402
from lessons import build_lesson  # noqa: E402
from packs import add_lessons, ensure_site  # noqa: E402

TR = Transcript("abc123XYZ_-", [
    Segment(0.0, 4.0, "Dobro veče, dragi gledaoci."),
    Segment(4.0, 9.0, "Danas igramo veoma važnu utakmicu protiv jakog tima."),
    Segment(9.0, 14.0, "Navijači su već na stadionu i atmosfera je odlična."),
    Segment(14.0, 20.0, "Trener kaže da je ekipa spremna za pobedu."),
    Segment(20.0, 26.0, "Utakmica počinje za deset minuta."),
])
VIDEO = Video("abc123XYZ_-", "Najava utakmice", "Sport kanal", duration_sec=600, audio_lang="sr")

GOOD = {
    "lessonTitle": "Najava velike utakmice",
    "clips": [{
        "startSec": 4.0, "endSec": 14.0,
        "gist": {"promptSr": "O čemu se priča?", "promptEn": "What is it about?",
                 "options": ["A football match", "A recipe", "A concert", "The weather"], "correctIndex": 0},
        "cloze": {"sentenceSr": "Navijači su već na ___ i atmosfera je odlična.", "answer": "stadionu"},
        "dictation": {"phraseSr": "veoma važnu utakmicu"},
    }, {
        "startSec": 14.0, "endSec": 26.0,
        "gist": {"promptEn": "What does the coach say?",
                 "options": ["The team is ready", "The game is cancelled", "It is raining", "He is leaving"],
                 "correctIndex": 0},
        "cloze": {"sentenceSr": "Utakmica počinje za deset ___.", "answer": "minuta"},
        "dictation": {"phraseSr": "this phrase is not spoken"},  # must be rejected
    }],
    "vocab": [
        {"sr": "utakmica", "en": ["match"], "distractorsEn": ["coach", "fan", "goal"]},
        {"sr": "kolač", "en": ["cake"], "distractorsEn": ["a", "b", "c"]},  # not spoken -> rejected
    ],
}


def test_transliteration():
    assert to_latin("Добро вече, Љубљана, Џон, Ђорђе") == "Dobro veče, Ljubljana, Džon, Đorđe"
    assert has_cyrillic("pozdrav здраво") and not has_cyrillic("zdravo")
    assert fold("Šta, ČAŠA?! đak") == "sta casa djak"


def test_parse_duration():
    assert parse_duration("PT1H2M3S") == 3723
    assert parse_duration("PT45S") == 45


def test_build_lesson_keeps_only_grounded_exercises():
    lesson, vocab, rejected = build_lesson(VIDEO, TR, "sport", "v_sport_x", llm=lambda _: json.dumps(GOOD))
    types = [e["type"] for e in lesson["exercises"]]
    assert types.count("videoGist") == 2
    assert types.count("videoCloze") == 2
    assert types.count("videoTranslate") == 1  # the unspoken phrase is dropped
    assert any("dictation not in captions" in r for r in rejected)
    assert [v["sr"] for v in vocab] == ["utakmica"]
    dictation = next(e for e in lesson["exercises"] if e["type"] == "videoTranslate")
    assert dictation["accepted"] == ["veoma važnu utakmicu"]
    assert all(e.get("youtubeId") == VIDEO.video_id for e in lesson["exercises"] if e["type"].startswith("video"))


def test_cyrillic_model_output_is_transliterated():
    cyr = json.loads(json.dumps(GOOD))
    cyr["clips"][0]["dictation"]["phraseSr"] = "веома важну утакмицу"
    lesson, _, _ = build_lesson(VIDEO, TR, "sport", "v_sport_y", llm=lambda _: json.dumps(cyr))
    assert any(e.get("accepted") == ["veoma važnu utakmicu"] for e in lesson["exercises"])


def test_clip_outside_video_rejected():
    bad = json.loads(json.dumps(GOOD))
    for c in bad["clips"]:
        c["startSec"], c["endSec"] = 900, 910
    lesson, _, rejected = build_lesson(VIDEO, TR, "sport", "v_sport_z", llm=lambda _: json.dumps(bad))
    assert lesson is None and any("outside video" in r for r in rejected)


def test_pack_build_and_version_bump(tmp_path):
    ensure_site(tmp_path)
    lesson, vocab, _ = build_lesson(VIDEO, TR, "sport", "v_sport_a", llm=lambda _: json.dumps(GOOD))
    s1 = add_lessons(tmp_path, "sport", "Sport", [lesson], vocab, raw_base="https://x/content")
    lesson2 = dict(lesson, id="v_sport_b")
    s2 = add_lessons(tmp_path, "sport", "Sport", [lesson2], [], raw_base="https://x/content")
    assert (s1["version"], s2["version"]) == (1, 2)
    index = json.loads((tmp_path / "packs/index.json").read_text())
    assert [p["id"] for p in index["packs"]] == ["yt-sport"]
    manifest_bytes = (tmp_path / "packs/yt-sport/manifest.json").read_bytes()
    import hashlib
    assert index["packs"][0]["sha256"] == hashlib.sha256(manifest_bytes).hexdigest()
    manifest = json.loads(manifest_bytes)
    unit = json.loads((tmp_path / "packs/yt-sport/unit.json").read_text())
    assert manifest["units"][0]["kind"] == "video" and manifest["units"][0]["topics"] == ["sport"]
    assert manifest["units"][0]["lessons"] == ["v_sport_b", "v_sport_a"]  # newest first
    assert {v["id"] for v in unit["vocab"]} == {r for l in unit["lessons"] for e in l["exercises"] for r in e.get("vocabRefs", [])}
    assert index["packs"][0]["url"] == "https://x/content/packs/yt-sport/manifest.json"
