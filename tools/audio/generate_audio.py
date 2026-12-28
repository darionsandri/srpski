#!/usr/bin/env python3
"""Pre-generates Serbian audio for every phrase the app speaks, using ElevenLabs.

  ELEVENLABS_API_KEY=... python tools/audio/generate_audio.py            # dry run: count + cost
  ELEVENLABS_API_KEY=... python tools/audio/generate_audio.py --yes      # generate

Clips land in app/src/main/assets/audio/<key>.mp3, where platform/Tts.kt picks
them up (same key function). Already-generated clips are skipped, so re-running
after adding lessons only pays for the new phrases.

Default voice: "Vuk" (GLN45KNb8awuFuikUQiQ), a Serbian voice from the ElevenLabs
voice library. Only Eleven v3 and v4 support Serbian (Multilingual v2 and Flash don't).
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONTENT = REPO / "app/src/main/assets/content"
OUT = REPO / "app/src/main/assets/audio"
DEFAULT_VOICE = "GLN45KNb8awuFuikUQiQ"  # Vuk
DEFAULT_MODEL = "eleven_v3"
PRICE_PER_1K = 0.08  # USD, API pay-as-you-go for v3/v4 as of Dec 2026; check elevenlabs.io/pricing/api


def normalize(text: str) -> str:
    t = " ".join(text.lower().split())
    return t.rstrip(".,!?").strip()


def audio_key(text: str) -> str:
    """Must match Tts.audioKey() in the app."""
    return hashlib.sha1(normalize(text).encode("utf-8")).hexdigest()[:16]


def spoken_phrases() -> dict[str, str]:
    """key -> text for everything the app can speak aloud."""
    phrases: dict[str, str] = {}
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


def synthesize(api_key: str, voice: str, model: str, text: str) -> bytes:
    import requests
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
        params={"output_format": "mp3_44100_64"},
        headers={"xi-api-key": api_key, "Content-Type": "application/json"},
        json={"text": text, "model_id": model},
        timeout=60,
    )
    if r.status_code == 429:
        time.sleep(5)
        return synthesize(api_key, voice, model, text)
    r.raise_for_status()
    return r.content


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true", help="actually call ElevenLabs (default: dry run)")
    ap.add_argument("--voice", default=DEFAULT_VOICE)
    ap.add_argument("--model", default=DEFAULT_MODEL, help="eleven_v3 (default) or a v4 model id")
    ap.add_argument("--limit", type=int, default=0, help="only the first N missing phrases (for a test)")
    args = ap.parse_args()

    phrases = spoken_phrases()
    OUT.mkdir(parents=True, exist_ok=True)
    missing = {k: t for k, t in phrases.items() if not (OUT / f"{k}.mp3").exists()}
    if args.limit:
        missing = dict(list(missing.items())[: args.limit])
    chars = sum(len(t) for t in missing.values())
    print(f"{len(phrases)} phrases, {len(missing)} missing, {chars} characters "
          f"≈ ${chars / 1000 * PRICE_PER_1K:.2f} at ${PRICE_PER_1K}/1K")
    if not args.yes:
        print("Dry run. Add --yes to generate.")
        return 0
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        print("ELEVENLABS_API_KEY is not set"); return 2
    for i, (k, text) in enumerate(missing.items(), 1):
        (OUT / f"{k}.mp3").write_bytes(synthesize(key, args.voice, args.model, text))
        print(f"[{i}/{len(missing)}] {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
