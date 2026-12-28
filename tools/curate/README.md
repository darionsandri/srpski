# Video lesson curation

Finds Serbian YouTube videos for each interest topic, turns 2–3 short clips per
video into exercises (gist question, fill-the-gap, dictation, vocab), and
publishes them as content packs on this repo's `content` branch. The app installs
packs that match your interests automatically (Settings → "Auto-add lessons").

## How it decides what's safe to ship
Claude drafts clips and exercises from the captions, then `lessons.validate()`
keeps only exercises that are provably grounded in the captions of that exact
clip: timestamps inside the video, cloze answers and dictation phrases present
in the clip text, Latin script only, four distinct options. A video with fewer
than two surviving video exercises is skipped. Every processed video id is
recorded in `state/seen.json` so nothing is paid for twice.

## One-time setup (GitHub Action, weekly)
1. YouTube Data API key: Google Cloud Console → enable "YouTube Data API v3" →
   Credentials → API key. Free quota is 10,000 units/day; one run uses ~1,000.
2. Anthropic API key: console.anthropic.com (billed separately from a Claude
   subscription).
3. Repo → Settings → Secrets and variables → Actions → add `YOUTUBE_API_KEY`
   and `ANTHROPIC_API_KEY`.
4. Actions → "Curate video lessons" → Run workflow. It also runs every Monday.

## Run locally instead
    pip install -r tools/curate/requirements.txt
    git worktree add ../srpski-site content
    YOUTUBE_API_KEY=... ANTHROPIC_API_KEY=... \
      python tools/curate/curate.py --site ../srpski-site --topics sport,food --per-topic 3
    cd ../srpski-site && git add -A && git commit -m "curated" && git push origin content
Use `--dry-run` to see which videos would be picked without calling Claude.

## Cost
About $0.02–0.05 of Claude usage per video (a few thousand tokens of captions in,
~1.5k tokens out). Default run: 6 topics × 3 videos ≈ $0.50/week. YouTube: free.

## Caveats
- Captions come from the unofficial `youtube-transcript-api`; YouTube's official
  API only lets channel owners download captions. Fine for personal use; revisit
  before a public Play Store release. YouTube sometimes blocks this library from
  cloud IPs (like GitHub runners) — if the Action reports "no serbian captions"
  for everything, run it locally from home instead.
- Auto-generated Serbian captions contain errors. Human captions are tried first;
  pass `--no-auto-captions` to use only those.
- Clips play in the official embedded player, so nothing is downloaded or rehosted.
