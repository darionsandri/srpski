"""Turns a transcript into validated Srpski video exercises using Claude.

The model proposes clips and exercises; nothing is trusted until it passes
validate(): timestamps inside the video, answers present in the captions for
that exact clip, Latin script only, well-formed options.
"""
from __future__ import annotations
import json
import os
import re
from youtube import Transcript, Video, clip_text
from translit import fold, has_cyrillic, to_latin

MODEL = os.environ.get("CURATE_MODEL", "claude-sonnet-5-5")
MAX_SEGMENTS = 260

PROMPT = """You are writing listening lessons for an A1–A2 learner of Serbian (ekavian, Latin script).
Below are timestamped Serbian captions from a YouTube video.

Video: "{title}" — channel: {channel} — topic: {topic}

Captions (seconds):
{captions}

First, pick ONE longer stretch of 60–180 seconds of continuous, clear speech for a "watch and answer" task,
and write 4–5 comprehension questions about what is said in it. Each question needs "evidence": 3–12 words copied
exactly from the captions inside that stretch that prove the answer.

Then pick 2 or 3 clips, each 6–20 seconds long, where the speech is clear, everyday and useful.
Avoid music-only parts, crosstalk, names lists and anything offensive.
For each clip write exercises that only use words actually spoken in that clip's captions.

Return ONLY a JSON object, no prose:
{{
  "lessonTitle": "short Serbian title (max 50 chars, Latin script)",
  "watch": {{
    "startSec": 30.0, "endSec": 150.0,
    "questions": [
      {{"promptSr": "simple Serbian question", "promptEn": "same in English",
        "options": ["4 short English answers"], "correctIndex": 0,
        "evidence": "exact caption words that prove the answer"}}
    ]
  }},
  "clips": [
    {{
      "startSec": 12.0, "endSec": 24.5,
      "gist": {{"promptSr": "simple Serbian question about the clip",
                "promptEn": "same question in English",
                "options": ["4 short English answers"], "correctIndex": 0}},
      "cloze": {{"sentenceSr": "one caption sentence from the clip with exactly one word replaced by ___",
                 "answer": "the removed word exactly as in the captions"}},
      "dictation": {{"phraseSr": "2–6 consecutive words copied exactly from the clip captions"}}
    }}
  ],
  "vocab": [
    {{"sr": "word or short phrase from the clips (base form)", "en": ["meaning"],
      "distractorsEn": ["3 wrong but plausible English meanings"]}}
  ]
}}
Give 3–6 vocab items. All Serbian must be Latin script."""


def format_captions(tr: Transcript) -> str:
    return "\n".join(f"[{s.start:.1f}-{s.end:.1f}] {s.text}" for s in tr.segments[:MAX_SEGMENTS])


def call_claude(prompt: str) -> str:
    import anthropic
    client = anthropic.Anthropic()
    msg = client.messages.create(model=MODEL, max_tokens=8000, messages=[{"role": "user", "content": prompt}])
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


def extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in model output")
    blob = m.group(0)
    try:
        return json.loads(blob)
    except json.JSONDecodeError:
        # common slips: trailing commas, smart quotes used as JSON delimiters
        fixed = re.sub(r",\s*([}\]])", r"\1", blob)
        return json.loads(fixed)


def _no_punct(s: str) -> str:
    """Lowercase and drop punctuation but keep č ć š ž đ — matches how the app grades."""
    return " ".join("".join(ch if ch.isalnum() or ch.isspace() else " " for ch in s.lower()).split())


def _latin(s: str) -> str:
    return to_latin(s or "").strip()


def validate(raw: dict, tr: Transcript, video: Video, lesson_prefix: str) -> tuple[list[dict], list[dict], list[str]]:
    """Returns (exercises, vocab, rejection_reasons)."""
    exercises, vocab, rejected = [], [], []
    n = 0

    def nid():
        nonlocal n
        n += 1
        return f"{lesson_prefix}_e{n:02d}"

    exercises += _watch_and_answer(raw.get("watch") or {}, tr, video, nid, rejected)

    for clip in raw.get("clips", [])[:3]:
        try:
            start, end = float(clip["startSec"]), float(clip["endSec"])
        except (KeyError, TypeError, ValueError):
            rejected.append("clip without numeric timestamps"); continue
        if not 0 <= start < end or (video.duration_sec and end > video.duration_sec):
            rejected.append(f"clip {start}-{end} outside video"); continue
        if not 4 <= end - start <= 25:
            rejected.append(f"clip {start}-{end} wrong length"); continue
        spoken = clip_text(tr, start, end)
        folded = fold(spoken)
        if len(folded.split()) < 4:
            rejected.append(f"clip {start}-{end} has almost no speech"); continue
        base = {"youtubeId": video.video_id, "startSec": int(start), "endSec": int(round(end + 0.5)),
                "diacriticsSensitive": False}

        g = clip.get("gist") or {}
        opts = [str(o).strip() for o in g.get("options", [])]
        ci = g.get("correctIndex")
        if len(opts) == 4 and len(set(opts)) == 4 and isinstance(ci, int) and 0 <= ci < 4 and g.get("promptEn"):
            ex = dict(base, id=nid(), type="videoGist", promptEn=str(g["promptEn"]).strip(),
                      options=opts, correctIndex=ci)
            if g.get("promptSr") and not has_cyrillic(_latin(g["promptSr"])):
                ex["promptSr"] = _latin(g["promptSr"])
            exercises.append(ex)
        else:
            rejected.append("bad gist")

        c = clip.get("cloze") or {}
        sentence, answer = _latin(c.get("sentenceSr", "")), _latin(c.get("answer", ""))
        if sentence.count("___") == 1 and answer and fold(answer) and \
                re.search(rf"\b{re.escape(fold(answer))}\b", folded) and \
                fold(sentence.replace("___", answer)) in folded:
            exercises.append(dict(base, id=nid(), type="videoCloze", transcriptSr=sentence,
                                  accepted=[answer.lower()]))
        else:
            rejected.append(f"cloze not in captions: {answer!r}")

        d = clip.get("dictation") or {}
        phrase = _latin(d.get("phraseSr", ""))
        words = fold(phrase).split()
        if 2 <= len(words) <= 6 and f" {fold(phrase)} " in f" {folded} ":
            exercises.append(dict(base, id=nid(), type="videoTranslate", transcriptSr=phrase,
                                  accepted=[_no_punct(phrase)]))
        else:
            rejected.append(f"dictation not in captions: {phrase!r}")

    all_spoken = fold(" ".join(s.text for s in tr.segments))
    for i, v in enumerate(raw.get("vocab", [])[:6]):
        sr = _latin(v.get("sr", ""))
        en = [str(e).strip() for e in v.get("en", []) if str(e).strip()]
        distractors = [str(e).strip() for e in v.get("distractorsEn", []) if str(e).strip()][:3]
        if not sr or not en or len(distractors) < 3 or not fold(sr) or fold(sr).split()[0][:4] not in all_spoken:
            rejected.append(f"bad vocab {sr!r}"); continue
        vid = f"voc_{lesson_prefix}_{i}"
        vocab.append({"id": vid, "sr": sr, "en": en, "tags": ["video"]})
        options = [en[0]] + [d for d in distractors if d != en[0]][:3]
        if len(set(options)) == 4:
            exercises.append({"id": nid(), "type": "multipleChoice", "promptSr": sr,
                              "options": options, "correctIndex": 0, "vocabRefs": [vid]})
    return exercises, vocab, rejected


WATCH_MIN, WATCH_MAX = 30, 200


def _watch_and_answer(w: dict, tr: Transcript, video: Video, nid, rejected: list[str]) -> list[dict]:
    """A videoWatch step over a 1–3 minute stretch, then the questions whose evidence
    really appears in that stretch's captions. Needs at least 3 grounded questions."""
    try:
        start, end = float(w["startSec"]), float(w["endSec"])
    except (KeyError, TypeError, ValueError):
        rejected.append("no watch segment"); return []
    if not 0 <= start < end or (video.duration_sec and end > video.duration_sec) \
            or not WATCH_MIN <= end - start <= WATCH_MAX:
        rejected.append(f"watch segment {start}-{end} invalid"); return []
    spoken = clip_text(tr, start, end)
    folded = f" {fold(spoken)} "
    base = {"youtubeId": video.video_id, "startSec": int(start), "endSec": int(round(end + 0.5))}
    questions = []
    for q in w.get("questions", [])[:5]:
        opts = [str(o).strip() for o in q.get("options", [])]
        ci = q.get("correctIndex")
        ev = fold(_latin(q.get("evidence", "")))
        if not (len(opts) == 4 and len(set(opts)) == 4 and isinstance(ci, int) and 0 <= ci < 4):
            rejected.append("bad watch question options"); continue
        if len(ev.split()) < 3 or f" {ev} " not in folded:
            rejected.append(f"watch question evidence not in captions: {q.get('evidence')!r}"); continue
        ex = dict(base, type="videoQuestion", options=opts, correctIndex=ci,
                  promptEn=str(q.get("promptEn", "")).strip() or "Question about the video")
        if q.get("promptSr") and not has_cyrillic(_latin(q["promptSr"])):
            ex["promptSr"] = _latin(q["promptSr"])
        questions.append(ex)
    if len(questions) < 3:
        rejected.append("fewer than 3 grounded watch questions"); return []
    watch = dict(base, id=nid(), type="videoWatch", transcriptSr=spoken[:1500])
    return [watch] + [dict(q, id=nid()) for q in questions]


def build_lesson(video: Video, tr: Transcript, topic: str, lesson_id: str, llm=call_claude) -> tuple[dict | None, list[dict], list[str]]:
    prompt = PROMPT.format(title=video.title, channel=video.channel, topic=topic, captions=format_captions(tr))
    reply = llm(prompt)
    try:
        raw = extract_json(reply)
    except ValueError as e:  # JSONDecodeError is a ValueError
        raw = extract_json(llm(
            "This JSON is invalid (" + str(e) + "). Return ONLY the corrected JSON, same content, "
            "with any double quotes inside strings escaped as \\\".\n\n" + reply))
    exercises, vocab, rejected = validate(raw, tr, video, lesson_id)
    video_ex = [e for e in exercises if e["type"].startswith("video") and e["type"] != "videoWatch"]
    if len(video_ex) < 2:
        return None, [], rejected + ["fewer than 2 valid video exercises"]
    title = _latin(raw.get("lessonTitle", "")) or video.title
    if has_cyrillic(title):
        title = video.title
    lesson = {"id": lesson_id, "title": title[:60], "exercises": exercises}
    return lesson, vocab, rejected
