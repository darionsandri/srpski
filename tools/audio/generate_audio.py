#!/usr/bin/env python3
"""Pre-generates Serbian audio for every phrase the app speaks, per voice provider.

  python tools/audio/generate_audio.py --provider elevenlabs           # dry run: count + cost
  ELEVENLABS_API_KEY=... python tools/audio/generate_audio.py --provider elevenlabs --yes

Providers and what each needs (env vars):
  elevenlabs  ELEVENLABS_API_KEY                   voice Vuk, model eleven_v3
  google      GOOGLE_TTS_API_KEY                   Chirp 3 HD, sr-RS (text sent as Cyrillic)
  azure       AZURE_SPEECH_KEY, AZURE_SPEECH_REGION  sr-Latn-RS-NicholasNeural

Clips land in app/src/main/assets/audio/<provider>/<key>.mp3, where
platform/Tts.kt finds them (same key function). Existing clips are skipped, so
re-running after adding lessons only pays for new phrases.
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

REPO = Path(__file__).resolve().parents[2]
CONTENT = REPO / "app/src/main/assets/content"
AUDIO = REPO / "app/src/main/assets/audio"


def normalize(text: str) -> str:
    t = " ".join(text.lower().split())
    return t.rstrip(".,!?").strip()


def audio_key(text: str) -> str:
    """Must match Tts.audioKey() in the app."""
    return hashlib.sha1(normalize(text).encode("utf-8")).hexdigest()[:16]


# --- Latin -> Cyrillic (for providers whose Serbian voice reads Cyrillic) ---
_DIGRAPHS = {"dž": "џ", "Dž": "Џ", "DŽ": "Џ", "lj": "љ", "Lj": "Љ", "LJ": "Љ", "nj": "њ", "Nj": "Њ", "NJ": "Њ"}
_SINGLE = dict(zip("abvgdđežzijklmnoprstćufhcčš", "абвгдђежзијклмнопрстћуфхцчш"))
_SINGLE.update({k.upper(): v.upper() for k, v in list(_SINGLE.items())})


def to_cyrillic(text: str) -> str:
    out, i = [], 0
    while i < len(text):
        pair = text[i:i + 2]
        if pair in _DIGRAPHS:
            out.append(_DIGRAPHS[pair]); i += 2
        else:
            out.append(_SINGLE.get(text[i], text[i])); i += 1
    return "".join(out)


# --- providers ---
@dataclass
class Provider:
    id: str
    label: str
    env: tuple[str, ...]
    price_note: str
    usd_per_1k: float  # for the dry-run estimate; 0 when typically inside a free tier

    def synthesize(self, text: str, voice: str | None) -> bytes:
        raise NotImplementedError


def _post(url, **kw):
    import requests
    for attempt in range(4):
        r = requests.post(url, timeout=60, **kw)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(2 * (attempt + 1)); continue
        if not r.ok:
            raise RuntimeError(f"{r.status_code}: {r.text[:300]}")
        return r
    raise RuntimeError(f"gave up after retries: {r.status_code}")


class ElevenLabs(Provider):
    def __init__(self):
        super().__init__("elevenlabs", "ElevenLabs · Vuk", ("ELEVENLABS_API_KEY",),
                         "~$0.08 per 1K characters (v3/v4 API)", 0.08)

    def synthesize(self, text, voice):
        r = _post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice or 'GLN45KNb8awuFuikUQiQ'}",
                  params={"output_format": "mp3_44100_64"},
                  headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                  json={"text": text, "model_id": os.environ.get("ELEVENLABS_MODEL", "eleven_v3")})
        return r.content


class Google(Provider):
    def __init__(self):
        super().__init__("google", "Google · Chirp 3 HD", ("GOOGLE_TTS_API_KEY",),
                         "first 1M characters/month free, then $30 per 1M", 0.0)

    def synthesize(self, text, voice):
        r = _post("https://texttospeech.googleapis.com/v1/text:synthesize",
                  params={"key": os.environ["GOOGLE_TTS_API_KEY"]},
                  json={"input": {"text": to_cyrillic(text)},
                        "voice": {"languageCode": "sr-RS", "name": voice or "sr-RS-Chirp3-HD-Charon"},
                        "audioConfig": {"audioEncoding": "MP3"}})
        return base64.b64decode(r.json()["audioContent"])


class Azure(Provider):
    def __init__(self):
        super().__init__("azure", "Azure · Nicholas", ("AZURE_SPEECH_KEY", "AZURE_SPEECH_REGION"),
                         "0.5M neural characters/month free", 0.0)

    def synthesize(self, text, voice):
        name = voice or "sr-Latn-RS-NicholasNeural"
        lang = "-".join(name.split("-")[:-1])  # sr-Latn-RS
        ssml = (f'<speak version="1.0" xml:lang="{lang}"><voice name="{name}">'
                f"{escape(text)}</voice></speak>")
        region = os.environ["AZURE_SPEECH_REGION"]
        r = _post(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
                  headers={"Ocp-Apim-Subscription-Key": os.environ["AZURE_SPEECH_KEY"],
                           "Content-Type": "application/ssml+xml",
                           "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
                           "User-Agent": "srpski-audio"},
                  data=ssml.encode("utf-8"))
        return r.content


PROVIDERS = {p.id: p for p in (ElevenLabs(), Google(), Azure())}

# A fixed sentence every provider renders, used by the in-app voice preview.
PREVIEW_TEXT = "Dobar dan! Kako si? Ja sam tvoj glas za učenje srpskog."


def spoken_phrases() -> dict[str, str]:
    """key -> text for everything the app can speak aloud."""
    phrases: dict[str, str] = {audio_key(PREVIEW_TEXT): PREVIEW_TEXT}
    for f in sorted(CONTENT.glob("*.json")):
        if f.name == "course.json":
            continue
        data = json.loads(f.read_text("utf-8"))
        for v in data.get("vocab", []):
            phrases.setdefault(audio_key(v["sr"]), v["sr"])
        for lesson in data.get("lessons", []):
            for ex in lesson.get("exercises", []):
                for field in ("audioText", "promptSr"):
                    if ex.get(field):
                        phrases.setdefault(audio_key(ex[field]), ex[field])
    return phrases


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True, choices=sorted(PROVIDERS))
    ap.add_argument("--voice", help="override the provider's default voice id/name")
    ap.add_argument("--yes", action="store_true", help="actually call the API (default: dry run)")
    ap.add_argument("--limit", type=int, default=0, help="only the first N missing phrases (for a test)")
    args = ap.parse_args()

    p = PROVIDERS[args.provider]
    out = AUDIO / p.id
    phrases = spoken_phrases()
    missing = {k: t for k, t in phrases.items() if not (out / f"{k}.mp3").exists()}
    if args.limit:
        # Always include the preview sentence so the Settings preview works after a test run.
        pk = audio_key(PREVIEW_TEXT)
        head = dict(list(missing.items())[: args.limit])
        if pk in missing:
            head[pk] = PREVIEW_TEXT
        missing = head
    chars = sum(len(t) for t in missing.values())
    print(f"{p.label}: {len(phrases)} phrases, {len(missing)} missing, {chars} characters "
          f"(≈ ${chars / 1000 * p.usd_per_1k:.2f}; {p.price_note})")
    if not args.yes:
        print("Dry run. Add --yes to generate.")
        return 0
    unset = [e for e in p.env if not os.environ.get(e)]
    if unset:
        print("Missing environment variables: " + ", ".join(unset)); return 2
    out.mkdir(parents=True, exist_ok=True)
    for i, (k, text) in enumerate(missing.items(), 1):
        (out / f"{k}.mp3").write_bytes(p.synthesize(text, args.voice))
        print(f"[{i}/{len(missing)}] {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
