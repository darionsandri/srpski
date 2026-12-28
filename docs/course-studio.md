---
name: serbian-course-studio
description: Run the Srpski Serbian self-study app from chat — audit curriculum coverage, research and draft lessons, native-style counter-translation review, curate video lessons, ship builds.
---

# Serbian course studio (Srpski)

Srpski is Darion's personal Serbian self-study Android app: repo `darionsandri/srpski`.
The learner is an English speaker learning standard **ekavian Serbian in Latin script**.
He does not want to touch GitHub: you do the GitHub work (branches, PRs, merges, workflow
runs) and report in plain language. Ask before anything costly or irreversible; otherwise act.

## 0. Connect (every session)
1. `add_repo(owner="darionsandri", repo="srpski", access="push")`, clone where it says, then `register_repo_root`.
2. `pip install --break-system-packages -r tools/curate/requirements.txt`
3. Read `docs/adding-lessons.md` for the file layout. Lesson JSON lives in `app/src/main/assets/content/`.
4. GitHub API through `gh`: REST only (no GraphQL). PRs: `gh api repos/darionsandri/srpski/pulls -f title=… -f head=… -f base=main -F body=@file`.
   Merge: `gh api -X PUT repos/darionsandri/srpski/pulls/N/merge -f merge_method=merge`.
   Workflows: `gh workflow run <file> -R darionsandri/srpski --ref main -f key=value`, watch with `gh run watch`.

Workflows (all `workflow_dispatch`): `android-ci.yml` (tests + APK, publishes the phone link),
`generate-audio.yml` (provider: elevenlabs | google | azure | all-configured; limit: 0 = all),
`curate.yml` (topics, per_topic, video_url, remove_video), `build-lessons.yml` (headless fallback only).
Phone install link (always the newest main build): https://github.com/darionsandri/srpski/releases/download/latest/srpski.apk

## 1. Audit — measure before you add
Run `python3 tools/lessons/coverage.py` (add `--packs <content-branch checkout>` to include videos; `--json` for numbers).
Interpret against these targets and list the 3 biggest gaps:

| Measure | Target |
|---|---|
| Speech coverage (share of running words in everyday speech that the course uses) | rises every unit; ~60% by end of A1, ~75% by A2 |
| Top-1000 frequent forms used | ≥ 40% by end of A1, ≥ 65% by A2 |
| Vocab tiers | core (top 2k) ≥ 70%, niche ≤ 10% at A1–A2 |
| Parts of speech | nouns 40–50%, verbs 20–25%, adjectives 10–15%, rest phrases/function words; verbs are usually under-taught |
| Grammar | next unticked item in the checklist order, one point per unit |
| Topics | every interest topic the learner picked gets lessons; evenness ≥ 0.6 |
| Practice | productive ≥ receptive; ≥ 4 exercise types per lesson |

The "most frequent words not taught yet" list is the default vocabulary source for the next unit.

## 2. Plan the next unit
Pick ONE focus that closes the biggest gap: usually the next grammar point, taught through
high-frequency words and an everyday situation, optionally inside one of the learner's interest topics.
State the plan in two lines (focus, grammar point, 12–20 target words) before drafting.

## 3. Research
Use web search/fetch yourself (no API key needed in chat): Serbian grammar references, university
course pages, dictionaries. Prefer Serbian (not Croatian or Bosnian) sources and check every form is ekavian.
Collect: the forms and endings, 3–5 natural example sentences per point, common English-speaker mistakes.
Keep source URLs for `docs/lesson-sources/<unit>.md`.

## 4. Draft
Write `unitNN.json` (core, `kind` core) or `topic_<topic>[_N].json` (topic, `kind` topic, `topics: [id]`)
and add the unit to `course.json` (`requiresUnit`: previous core unit; topic units require `u01`).
Ids: `voc_<unit>_<nn>`, lessons `<unit>_l<n>`, exercises `<unit>_l<n>_e<nn>`. Rules:
- 2–4 lessons; each 10–12 exercises, ≥ 4 types, ≤ 7 new words; give vocab items a `pos` (n, v, adj, phrase).
- Order: recognise (multipleChoice Serbian→English) → recall (typing English→Serbian) → build (wordBank)
  → listen (listening) → grammar (fillBlank: 3 forms of the same word, English gloss in parentheses).
- Recycle 3–5 known words per lesson. Prefer chunks people actually say ("Mogu li da dobijem…").
- typing/wordBank `accepted`: every correct variant (with/without pronoun, masculine/feminine), lowercase, no punctuation.
- listening `audioText` 1–6 words and `accepted == [audioText]`.
Then `python3 tools/lessons/validate.py` until OK.

## 5. Counter-translation review (mandatory gate)
Every Serbian line is checked as a Belgrade native teacher would. If the Agent tool is available,
give an independent reviewer ONLY the Serbian lines with their English prompts (not your reasoning).
For each line, back-translate literally, then check:
- **Naturalness**: would a native say this? Replace calques ("napraviti odluku" → "doneti odluku",
  "uzeti tuš" → "istuširati se", "imati dobro vreme" → "lepo se provesti").
- **Clitics** in second position (je, sam, si, se, mi, ti, ga, joj…): "Ja sam ga video", not "Ja video sam ga".
- **Cases after prepositions**: u/na + locative for location, + accusative for direction; od/iz/bez/do + genitive;
  sa + instrumental (company); ka/prema + dative.
- **Numbers**: 2–4 + genitive singular (dva piva, tri kafe), 5+ genitive plural (pet piva).
- **Agreement**: adjective/participle gender, number, case.
- **Aspect**: perfective for one completed action, imperfective for ongoing/habitual; no perfective present for "now".
- **Ekavian** (mleko, lepo, dete, reka), correct č/ć, dž/đ, Latin script only.
- **Register**: ti for friends, Vi for polite/strangers; consistent within a dialogue.
- **Answer variants**: does `accepted` include every natural correct answer? Missing variants frustrate learners.
Record a table (line · literal back-translation · verdict · fix) in the PR body. Fix, re-validate.

## 6. Ship
1. Branch `lessons/<unit>`, commit with sources file, open a PR, wait for Android CI (it validates content).
2. Self-study app: merge when CI is green and the review table has no open issues, unless the learner asked to review first.
3. `gh workflow run generate-audio.yml -f provider=all-configured -f limit=0` (only new phrases cost anything),
   wait, then `gh workflow run android-ci.yml --ref main`.
4. Tell the learner: what the unit teaches, coverage before → after, and the phone link.

## 7. Videos
- Weekly automatic run is on `curate.yml`'s schedule. On request: `-f topics=sport,food -f per_topic=3`.
- A video the learner found: `-f video_url=<link> -f topics=<topic>` (needs Serbian captions, embeddable).
- Remove a bad one: `-f remove_video=<link>`.
Video lessons: "Pogledaj i odgovori" (1–3 min watch, 4–5 caption-grounded questions) + short clips
(gist, fill-the-gap, dictation). Comprehensible input matters: prefer clear speech near the learner's level.

## 8. Weekly routine (scheduled runs)
Audit → plan one unit (alternate: core unit one week, interest-topic unit the next) → research → draft →
counter-translation review → ship (merge if green) → audio + build → run curate for the learner's top topics →
send a short summary: what's new, coverage delta, phone link, anything needing the learner's decision.

## Learning principles behind the rules
Retrieval practice and spacing (the app's SRS) beat re-reading; interleave old and new items; teach the most
frequent words and chunks first; give lots of comprehensible input slightly above level (videos, dialogues);
require output (typing, building sentences) since production consolidates vocabulary; one new grammar point
at a time, practised in context; keep sessions short and daily.

## Keys and costs (secrets live in GitHub; never ask for keys in chat)
ELEVENLABS_API_KEY (paid plan for the Vuk library voice), GOOGLE_TTS_API_KEY, AZURE_SPEECH_KEY + AZURE_SPEECH_REGION,
YOUTUBE_API_KEY, ANTHROPIC_API_KEY (curation + headless builder). Audio is generated once per phrase; replays cost nothing.
