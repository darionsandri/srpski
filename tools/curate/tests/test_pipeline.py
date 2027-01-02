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
    Segment(26.0, 34.0, "Na stadionu je danas više od trideset hiljada ljudi."),
    Segment(34.0, 42.0, "Domaći tim igra u crvenim dresovima, a gosti u belim."),
    Segment(42.0, 50.0, "Vreme je lepo, sunčano i toplo za ovo doba godine."),
    Segment(50.0, 60.0, "Posle utakmice razgovaraćemo sa trenerom i kapitenom."),
])
VIDEO = Video("abc123XYZ_-", "Najava utakmice", "Sport kanal", duration_sec=600, audio_lang="sr")

WATCH = {
    "startSec": 26.0, "endSec": 60.0,
    "questions": [
        {"promptSr": "Koliko ljudi je na stadionu?", "promptEn": "How many people are at the stadium?",
         "options": ["Over 30,000", "About 3,000", "Over 300,000", "Nobody"], "correctIndex": 0,
         "evidence": "više od trideset hiljada ljudi"},
        {"promptSr": "Kakve dresove nosi domaći tim?", "promptEn": "What kits does the home team wear?",
         "options": ["Red", "White", "Blue", "Black"], "correctIndex": 0,
         "evidence": "igra u crvenim dresovima"},
        {"promptSr": "Kakvo je vreme?", "promptEn": "What's the weather like?",
         "options": ["Sunny and warm", "Rainy", "Snowy", "Windy and cold"], "correctIndex": 0,
         "evidence": "lepo, sunčano i toplo"},
        {"promptSr": "Ko svira himnu?", "promptEn": "Who plays the anthem?",
         "options": ["A band", "A choir", "A DJ", "Nobody"], "correctIndex": 0,
         "evidence": "orkestar svira himnu"},  # not in captions -> dropped
    ],
}

GOOD = {
    "lessonTitle": "Najava velike utakmice",
    "watch": WATCH,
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


def test_watch_and_answer_keeps_only_grounded_questions():
    lesson, _, rejected = build_lesson(VIDEO, TR, "sport", "v_sport_w", llm=lambda _: json.dumps(GOOD))
    ex = lesson["exercises"]
    assert ex[0]["type"] == "videoWatch" and ex[0]["startSec"] == 26 and "trideset hiljada" in ex[0]["transcriptSr"]
    questions = [e for e in ex if e["type"] == "videoQuestion"]
    assert len(questions) == 3 and all(q["youtubeId"] == VIDEO.video_id for q in questions)
    assert any("evidence not in captions" in r for r in rejected)


def test_watch_dropped_when_too_few_grounded_questions():
    raw = json.loads(json.dumps(GOOD))
    for q in raw["watch"]["questions"][:3]:
        q["evidence"] = "made up words here"
    lesson, _, rejected = build_lesson(VIDEO, TR, "sport", "v_sport_v", llm=lambda _: json.dumps(raw))
    assert not any(e["type"] in ("videoWatch", "videoQuestion") for e in lesson["exercises"])
    assert any("fewer than 3 grounded" in r for r in rejected)


def test_parse_video_id():
    from youtube import parse_video_id
    vid = "dQw4w9WgXcQ"
    for url in [vid, f"https://www.youtube.com/watch?v={vid}&t=42s", f"https://youtu.be/{vid}?si=x",
                f"https://m.youtube.com/watch?feature=share&v={vid}", f"https://www.youtube.com/shorts/{vid}",
                f"https://www.youtube.com/embed/{vid}"]:
        assert parse_video_id(url) == vid, url
    assert parse_video_id("https://example.com/video") is None


def test_remove_video_republishes_pack(tmp_path):
    from packs import remove_video
    ensure_site(tmp_path)
    lesson, vocab, _ = build_lesson(VIDEO, TR, "sport", "v_sport_r", llm=lambda _: json.dumps(GOOD))
    add_lessons(tmp_path, "sport", "Sport", [lesson], vocab, raw_base="https://x/content")
    assert remove_video(tmp_path, VIDEO.video_id) == ["yt-sport"]
    unit = json.loads((tmp_path / "packs/yt-sport/unit.json").read_text())
    index = json.loads((tmp_path / "packs/index.json").read_text())
    assert unit["lessons"] == [] and index["packs"][0]["version"] == 2
    assert remove_video(tmp_path, VIDEO.video_id) == []


def test_cyrillic_model_output_is_transliterated():
    cyr = json.loads(json.dumps(GOOD))
    cyr["clips"][0]["dictation"]["phraseSr"] = "веома важну утакмицу"
    lesson, _, _ = build_lesson(VIDEO, TR, "sport", "v_sport_y", llm=lambda _: json.dumps(cyr))
    assert any(e.get("accepted") == ["veoma važnu utakmicu"] for e in lesson["exercises"])


def test_clip_outside_video_rejected():
    bad = json.loads(json.dumps(GOOD))
    for c in bad["clips"]:
        c["startSec"], c["endSec"] = 900, 910
    bad["watch"]["startSec"], bad["watch"]["endSec"] = 900, 990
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


def test_one_video_end_to_end(tmp_path, monkeypatch):
    import argparse
    import curate
    import youtube as yt
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.setattr(yt, "fetch_transcript", lambda vid, allow_auto=True: TR)
    monkeypatch.setattr(curate, "build_lesson",
                        lambda v, tr, topic, lid: build_lesson(v, tr, topic, lid, llm=lambda _: json.dumps(GOOD)))
    ensure_site(tmp_path)
    args = argparse.Namespace(site=tmp_path, topics="sport", video="https://youtu.be/abc123XYZ_-",
                              no_auto_captions=False)
    labels = {"sport": "Sport"}
    assert curate.one_video(args, labels) == 0
    unit = json.loads((tmp_path / "packs/yt-sport/unit.json").read_text())
    assert unit["lessons"][0]["id"] == "v_sport_abc123XYZ__"
    assert unit["lessons"][0]["exercises"][0]["type"] == "videoWatch"


def test_blocked_captions_are_reported_not_hidden(monkeypatch):
    import pytest
    import youtube_transcript_api
    import youtube as yt

    class IpBlocked(Exception):
        pass

    class FakeApi:
        def list(self, vid):
            raise IpBlocked("blocked")

    monkeypatch.setattr(youtube_transcript_api, "YouTubeTranscriptApi", FakeApi)
    with pytest.raises(yt.CaptionsBlocked):
        yt.fetch_transcript("abc123XYZ_-")


def test_run_job_maps_workflow_inputs(monkeypatch):
    import run_job
    for k in ("TOPICS", "PER_TOPIC", "VIDEO_URL", "REMOVE_VIDEO", "RETRY"):
        monkeypatch.delenv(k, raising=False)
    assert run_job.curate_args() == ["--topics", "sport,food,music,travel,film,tech", "--per-topic", "3"]
    monkeypatch.setenv("RETRY", "true")
    assert run_job.curate_args()[-1] == "--retry-skipped"
    monkeypatch.setenv("TOPICS", "music,film")
    monkeypatch.setenv("VIDEO_URL", "https://youtu.be/abc123XYZ_-")
    assert run_job.curate_args() == ["--video", "https://youtu.be/abc123XYZ_-", "--topics", "music"]
    monkeypatch.setenv("REMOVE_VIDEO", "abc123XYZ_-")
    assert run_job.curate_args() == ["--remove", "abc123XYZ_-"]


def _fake_run(monkeypatch, tmp_path, fetch, build):
    import argparse
    import curate
    import youtube as yt
    monkeypatch.setattr(curate, "CAPTION_PAUSE_SEC", 0)
    monkeypatch.setenv("YOUTUBE_API_KEY", "k")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    ids = [f"vid{i:08d}" for i in range(10)]
    monkeypatch.setattr(yt, "search", lambda *a, **k: ids)
    monkeypatch.setattr(yt, "details", lambda key, xs: [yt.Video(x, x, "c", 600, "sr") for x in xs])
    monkeypatch.setattr(yt, "fetch_transcript", fetch)
    monkeypatch.setattr(curate, "build_lesson", build)
    monkeypatch.setattr(sys, "argv", ["curate.py", "--site", str(tmp_path), "--topics", "sport", "--per-topic", "3"])
    return curate.main()


def test_stops_on_billing_error_without_marking_videos(monkeypatch, tmp_path):
    def build(*a):
        raise RuntimeError("400 Your credit balance is too low to access the Anthropic API")
    code = _fake_run(monkeypatch, tmp_path, lambda vid, allow_auto=True: TR, build)
    seen = json.loads((tmp_path / "state/seen.json").read_text())
    assert code == 3 and not any(v.startswith("llm error") for v in seen.values())


def test_stops_after_repeated_blocks(monkeypatch, tmp_path):
    import youtube as yt
    calls = []

    def fetch(vid, allow_auto=True):
        calls.append(vid)
        raise yt.CaptionsBlocked("IpBlocked")
    code = _fake_run(monkeypatch, tmp_path, fetch, lambda *a: (None, [], []))
    import curate
    assert code == 3 and len(calls) == curate.MAX_BLOCKS_IN_A_ROW
    seen = json.loads((tmp_path / "state/seen.json").read_text())
    assert "captions blocked" not in seen.values()  # blocked videos stay eligible


def test_invalid_json_gets_one_repair_round():
    import lessons
    calls = []

    def llm(prompt):
        calls.append(prompt)
        return '{"a": "x" "b": 1}' if len(calls) == 1 else '{"a": "x", "b": 1}'
    assert lessons.extract_json('{"a": [1, 2,], }') == {"a": [1, 2]}
    try:
        import youtube as yt
        lessons.build_lesson(yt.Video("vid00000000", "t", "c", 600, "sr"), TR, "sport", "l1", llm=llm)
    except Exception:
        pass
    assert len(calls) == 2 and "corrected JSON" in calls[1]
