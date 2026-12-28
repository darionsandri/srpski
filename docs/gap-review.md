# Gap review — Dec 2026

## Where Srpski stands
Core path (Osnove 1), 6 interest-topic units, auto-curated YouTube lessons,
7 exercise types, Leitner spaced repetition, weak-words practice, "I don't know",
streak/XP/trophies, interest personalisation, share-to-app ingest, Serbian-first UI.

## Market
Serbian is thinly served: Babbel has no Serbian course and Duolingo has none either;
the field is Ling, Drops, Clozemaster, Mango, Pimsleur, uTalk, plus tutor apps
(italki, HelloTalk). Common complaints across them: robotic voices and courses that
run out of substance quickly. Duolingo's 2026 investment is overwhelmingly in
speaking (Video Call, Speaking Adventures, Stories).

## What the research says matters
1. Spaced retrieval practice — the best-supported technique; effortful but successful recall.
2. Comprehensible input — lots of listening/reading just above your level.
3. Output — speaking and writing activate passive vocabulary.
4. Consistency — short daily sessions beat long irregular ones.

## Core gaps, in priority order
1. **Speaking** — no exercise makes you say anything. Add "say this" exercises using
   Android's on-device SpeechRecognizer (sr-RS, free) graded with the existing Grader,
   plus listen-and-repeat shadowing on the new audio clips.
2. **Native-quality audio** — pipeline is ready (docs/audio.md); generate and commit the clips.
3. **Content volume** — one core unit. Unit 2 (numbers, biti, food, first cases) exists
   from v0.3 and can be ported; aim for A1 complete (~10 units) before adding features.
4. **Grammar teaching for cases** — grammar-note plumbing exists with no UI. Add short
   case explainers before lessons and "why was this wrong" on fill-blank misses.
5. **Daily review session** — due SRS items only appear appended to lessons; add a
   standalone "Ponavljanje" session on the home screen.
6. **Stories / dialogues** — short graded dialogues per unit (comprehensible input),
   which also gives the TTS voice something meaningful to read.
7. **Reminders** — optional daily notification at a chosen time to protect the streak.
8. **Placement / test-out** — you know some basics; let units be skipped by a quick test.
9. **Diacritic helper** — č ć š ž đ buttons above the keyboard for typed answers.
10. **AI conversation** — roleplay with Claude is the strongest speaking tool, but needs a
    small backend so no API key ships in the app; a Phase 2 item.
