import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import coverage as cov  # noqa: E402


def test_words_transliterate_and_split():
    assert cov.words("Добро вече, Đorđe!") == ["dobro", "veče", "đorđe"]


def test_pos_heuristic():
    assert cov.guess_pos({"sr": "raditi"}) == "verb"
    assert cov.guess_pos({"sr": "želim"}) == "verb"
    assert cov.guess_pos({"sr": "zanimljiva"}) == "adjective"
    assert cov.guess_pos({"sr": "kafa"}) == "noun"
    assert cov.guess_pos({"sr": "dobar dan"}) == "phrase"
    assert cov.guess_pos({"sr": "kuća", "pos": "n"}) == "noun"


def test_serbian_text_skips_english_side():
    unit = {"vocab": [{"sr": "kafa", "en": ["coffee"]}], "lessons": [{"exercises": [
        {"type": "multipleChoice", "promptSr": "pivo", "options": ["beer", "wine"]},
        {"type": "multipleChoice", "promptEn": "water", "options": ["voda", "vino"]},
        {"type": "typing", "promptSr": "hleb", "accepted": ["bread"]},
        {"type": "fillBlank", "sentence": "Želim ___. (I want coffee.)", "options": ["kafu", "kafa"]},
    ]}]}
    text = " ".join(cov.serbian_text(unit))
    assert "voda" in text and "kafu" in text and "pivo" in text
    assert "beer" not in text and "bread" not in text and "coffee" not in text


def test_grammar_past_tense_not_fooled_by_je_dobro():
    rx = dict((g, r) for g, _, _, r in cov.GRAMMAR)["past_tense"]
    import re
    assert not re.search(rx, "to je dobro")
    assert re.search(rx, "ja sam radio")
    assert re.search(rx, "gledala sam film")


def test_analyse_runs_on_bundled_course():
    a = cov.analyse()
    assert a["size"]["lessons"] > 0 and 0 < a["speech_coverage_pct"] < 100
    assert set(a["frequency_coverage_pct"]) == {"top100", "top500", "top1000", "top2000", "top5000"}
    assert a["top_missing_words"] and "Srpski course coverage" in cov.report(a)


def test_past_tense_ignores_hvala():
    import re
    rx = dict((g, r) for g, _, _, r in cov.GRAMMAR)["past_tense"]
    assert not re.search(rx, "kako si hvala")
