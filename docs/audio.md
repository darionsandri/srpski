# Serbian audio

Settings → **Glas / Voice** picks who speaks Serbian:

| Option | Needs | Cost for this course (~850 characters today) |
|---|---|---|
| Best available (default) | nothing | uses the first recorded voice that's set up, else the phone |
| ElevenLabs · Vuk | `ELEVENLABS_API_KEY` | ~$0.08 per 1K characters → cents |
| Google · Chirp 3 HD | `GOOGLE_TTS_API_KEY` | first 1M characters/month free, then $30 per 1M |
| Azure · Nicholas | `AZURE_SPEECH_KEY` + `AZURE_SPEECH_REGION` | 0.5M characters/month free |
| Phone voice | nothing | free, offline, quality varies by phone |

Recorded voices are generated once, committed to `app/src/main/assets/audio/<provider>/`,
and shipped inside the app — no API key ever goes into the APK, they work offline,
and you pay per phrase once, not per listen. Each has a "Listen" button that plays
the same sentence so you can compare them by ear.

## Set up a provider (once)

### ElevenLabs (voice "Vuk")
1. Sign in at elevenlabs.io → your profile → **API Keys** → Create key (Text to Speech permission is enough).
2. Vuk (`GLN45KNb8awuFuikUQiQ`) is a voice-library voice. If generation fails saying the
   voice needs a paid plan, the Starter plan ($6/month, cancel after) covers this course.
3. GitHub repo → Settings → Secrets and variables → Actions → New secret: `ELEVENLABS_API_KEY`.

### Google Cloud (Chirp 3 HD)
1. console.cloud.google.com → pick or create a project (the YouTube one works) → **Billing** must be
   enabled even though this usage stays inside the free tier.
2. APIs & Services → Library → enable **Cloud Text-to-Speech API**.
3. APIs & Services → Credentials → Create credentials → API key → restrict it to Cloud Text-to-Speech API.
4. Add secret `GOOGLE_TTS_API_KEY`.
   Google's Serbian voices read Cyrillic, so the generator converts the Latin text automatically.
   Default voice `sr-RS-Chirp3-HD-Charon` (male); try `...-Kore` for a female voice.

### Azure (Nicholas)
1. portal.azure.com → Create a resource → **Speech** (Azure AI services) → pricing tier **Free F0**.
2. Open the resource → **Keys and Endpoint** → copy *Key 1* and *Location/Region* (e.g. `westeurope`).
3. Add secrets `AZURE_SPEECH_KEY` and `AZURE_SPEECH_REGION`.
   Uses `sr-Latn-RS-NicholasNeural`, which reads Latin script directly (`sr-Latn-RS-SophieNeural` is female).

## Generate
GitHub → Actions → **Generate audio** → Run workflow:
- Branch: the one you'll build (main after merging).
- Provider: one of them, or `all-configured`.
- Limit: `10` to audition a voice cheaply, `0` for everything.

The workflow commits the clips back to that branch. Then run **Android CI** (Run workflow)
to get a fresh APK, open Settings → Glas, and press Listen on each voice.
Re-running after adding lessons only generates the new phrases.

Locally instead:
    pip install requests
    python tools/audio/generate_audio.py --provider google            # dry run: count + cost
    GOOGLE_TTS_API_KEY=... python tools/audio/generate_audio.py --provider google --yes

Override a voice with `--voice` (an ElevenLabs voice id, Google voice name, or Azure voice name).
