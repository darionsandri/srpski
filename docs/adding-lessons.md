# Adding lessons

There are three kinds of lessons and each has one way in. Nothing ships without
passing `tools/lessons/validate.py`, which CI also runs on every build.

| Kind | Where it lives | How to add | You review |
|---|---|---|---|
| Core path (Osnove 1, 2, …) | bundled in the app (`assets/content/unitNN.json`) | Actions → **Build lessons**, kind = core | the pull request it opens |
| Interest topics (sport, food, …) | bundled (`assets/content/topic_*.json`) | Actions → **Build lessons**, kind = topic | the pull request it opens |
| Video lessons | downloaded packs (`content` branch) | Actions → **Curate video lessons**: automatic weekly, or paste one link | in the app; remove bad ones with one click |

## Core and topic units: Build lessons
1. Actions → **Build lessons** → Run workflow. Fill in *focus* in plain English
   ("numbers 1–100 and prices", "the past tense of common verbs", "ordering at a café").
2. Claude searches the web (Serbian grammars, course pages, dictionaries) and writes a research
   brief with sources, then designs the lessons from it, reusing words you already know.
3. The validator checks every exercise; one automatic repair round fixes what it flags.
4. A pull request opens with the new unit plus `docs/lesson-sources/<unit>.md` (sources + brief).
   Read the Serbian, then merge. Run **Generate audio** (only new phrases cost anything) and **Android CI**.

If the PR doesn't open by itself, enable repo Settings → Actions → General →
"Allow GitHub Actions to create and approve pull requests", or use the link the run prints.
Cost: a few cents of Claude usage plus web searches per unit.

## Video lessons: Curate video lessons
Each video lesson has two parts:
- **Pogledaj i odgovori** (watch and answer): a 1–3 minute stretch of the video, then 4–5
  questions. Every question must quote the caption line that proves its answer, and that quote is
  checked against the captions, so questions can't be about things the video doesn't say.
- **Short clips**: 6–20 second clips with a gist question, fill-the-gap and dictation, all checked
  against the captions of that clip.

Ways to get videos:
- **Automatic**: runs every Monday for your topics (or Run workflow now). Searches YouTube in Serbian,
  prefers human captions, skips videos it has seen.
- **One video you found**: copy its YouTube link → Run workflow → paste it in *video_url* and set
  *topics* to the topic it belongs to. The video needs Serbian captions (human or auto) and must allow embedding.
- **Remove a bad lesson**: Run workflow → paste the link in *remove_video*.

You never edit the video itself: a lesson stores the YouTube id and start/end seconds, and the
app plays that stretch in YouTube's embedded player. New packs reach the app automatically
(daily on Wi-Fi), or tap **Preuzmi video lekcije** on the home screen.

## Good-lesson rules the tools follow
- 10–12 exercises per lesson, at least 4 types, at most 7 new words.
- Recognise → recall → build sentences → listen → grammar, in that order.
- Re-use earlier words so they come back (spaced repetition handles the rest).
- One grammar point per unit; fill-the-blank options are forms of the same word.
- Standard ekavian Serbian, Latin script; every typed answer lists its valid variants
  (masculine/feminine, with or without the pronoun).
- Have a native speaker check units before a public release.

## By hand
Edit or add JSON in `app/src/main/assets/content/`, list the unit in `course.json`, then run
`python3 tools/lessons/validate.py`.
