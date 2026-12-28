import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import generate_audio as ga  # noqa: E402


class FakeResponse:
    def __init__(self, content=b"", payload=None):
        self.content = content
        self._payload = payload

    def json(self):
        return self._payload


def test_key_matches_app():
    assert ga.audio_key("Dobro veče!") == "0b8dc9dfc5c77fe3"


def test_to_cyrillic_handles_digraphs_and_case():
    assert ga.to_cyrillic("Ljubljana, njiva, džem, Đorđe, čaša, ćuprija, žaba, šuma") == \
        "Љубљана, њива, џем, Ђорђе, чаша, ћуприја, жаба, шума"
    assert ga.to_cyrillic("DOBRO VEČE") == "ДОБРО ВЕЧЕ"


def test_phrases_include_preview_and_lesson_audio():
    phrases = ga.spoken_phrases()
    assert ga.audio_key(ga.PREVIEW_TEXT) in phrases
    assert "dobro veče" in {t.lower() for t in phrases.values()}


def test_google_sends_cyrillic_and_decodes(monkeypatch):
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "k")
    seen = {}

    def fake_post(url, **kw):
        seen.update(kw)
        return FakeResponse(payload={"audioContent": base64.b64encode(b"mp3").decode()})

    monkeypatch.setattr(ga, "_post", fake_post)
    assert ga.PROVIDERS["google"].synthesize("Dobar dan", None) == b"mp3"
    assert seen["json"]["input"]["text"] == "Добар дан"
    assert seen["json"]["voice"]["name"] == "sr-RS-Chirp3-HD-Charon"


def test_azure_builds_latin_ssml(monkeypatch):
    monkeypatch.setenv("AZURE_SPEECH_KEY", "k")
    monkeypatch.setenv("AZURE_SPEECH_REGION", "westeurope")
    seen = {}

    def fake_post(url, **kw):
        seen["url"] = url
        seen.update(kw)
        return FakeResponse(content=b"mp3")

    monkeypatch.setattr(ga, "_post", fake_post)
    assert ga.PROVIDERS["azure"].synthesize("Riba & čips", None) == b"mp3"
    body = seen["data"].decode()
    assert 'xml:lang="sr-Latn-RS"' in body and "sr-Latn-RS-NicholasNeural" in body
    assert "Riba &amp; čips" in body
    assert seen["url"].startswith("https://westeurope.tts.speech.microsoft.com/")


def test_elevenlabs_uses_vuk_by_default(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    seen = {}

    def fake_post(url, **kw):
        seen["url"] = url
        seen.update(kw)
        return FakeResponse(content=b"mp3")

    monkeypatch.setattr(ga, "_post", fake_post)
    ga.PROVIDERS["elevenlabs"].synthesize("Zdravo", None)
    assert seen["url"].endswith("/GLN45KNb8awuFuikUQiQ")
    assert seen["json"]["model_id"] == "eleven_v3"
