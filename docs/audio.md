# Serbian audio

The app speaks Serbian through `platform/Tts.kt`: it plays a pre-generated clip
from `app/src/main/assets/audio/<key>.mp3` when one exists, otherwise the
phone's Serbian TTS voice.

## Recommended: ElevenLabs, voice "Vuk"
- Voice id `GLN45KNb8awuFuikUQiQ` (Serbian, from the ElevenLabs voice library).
- Only Eleven v3 / v4 support Serbian; Multilingual v2 and Flash v2.5 do not.
- API price ~$0.08 per 1,000 characters for v3/v4 (Dec 2026). The whole current
  course is ~800 characters, i.e. cents. A 20-unit course is roughly 50–150k
  characters: $4–12, one time. Starter plan ($6/mo, 75k chars) also works.

Generate:
    pip install requests
    python tools/audio/generate_audio.py                  # count + cost, no API calls
    ELEVENLABS_API_KEY=... python tools/audio/generate_audio.py --limit 10 --yes   # listen first
    ELEVENLABS_API_KEY=... python tools/audio/generate_audio.py --yes
Commit the mp3s. Re-running only generates phrases that don't have a clip yet.

## Alternatives evaluated
| Option | Serbian | Cost | Notes |
|---|---|---|---|
| ElevenLabs v3/v4 | Yes | ~$0.08 / 1k chars | Most natural; pick the voice by ear |
| Google Cloud Chirp 3 HD | Yes (sr-RS, Cyrillic) | free first 1M chars/mo, then $30/1M | Transliterate Latin→Cyrillic before sending |
| Azure Neural | Yes | 0.5M chars/mo free | Solid, more synthetic |
| Phone TTS (current fallback) | Depends on device | Free | Quality varies; needs the Serbian voice installed |

Why pre-generate instead of calling an API from the app: no API key inside the
APK (keys in apps can be extracted), works offline, identical audio every time,
and you pay once per phrase instead of per listen.
