#!/usr/bin/env python3
"""Researches a topic on the web and drafts a new Srpski unit for review.

  ANTHROPIC_API_KEY=... python tools/lessons/build_lessons.py --kind core --focus "numbers 1-20 and telling age" --level A1
  ANTHROPIC_API_KEY=... python tools/lessons/build_lessons.py --kind topic --topic food --focus "ordering at a café" --level A2

Two phases:
  1. Research — Claude with the web search tool gathers high-frequency vocabulary,
     the grammar involved, natural phrases and common learner mistakes, with sources.
  2. Design — Claude turns that brief into lessons in the app's exact JSON schema,
     reusing words the learner already knows and following the rules below.
Then validate.py checks everything; one automatic repair round fixes what it flags.
Output: the unit file + course.json entry + docs/lesson-sources/<unit>.md (the brief
and its sources) so a reviewer can check the Serbian before merging.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from validate import CONTENT, REPO, bundled_vocab, validate_all, validate_unit  # noqa: E402

MODEL = os.environ.get("LESSON_MODEL", "claude-sonnet-5-5")
SOURCES_DIR = REPO / "docs/lesson-sources"

RESEARCH_PROMPT = """You are researching material for a Serbian course (standard ekavian Serbian, Latin script) for an English speaker at CEFR {level}.
Unit focus: {focus}{topic_line}

Search the web for reliable sources (Serbian grammars, university course pages, reputable learner sites, dictionaries).
Find: 25-40 high-frequency words and short phrases for this focus; the grammar a learner needs for it at {level}
(forms, endings, word order) with correct examples; natural everyday sentences native speakers actually use;
and mistakes English speakers commonly make here. Prefer ekavian forms (mleko, not mlijeko). Latin script only.

Finish with ONLY a JSON object:
{{"vocab": [{{"sr": "...", "en": ["..."], "notes": "gender/aspect/plural if useful"}}],
  "grammar": [{{"point": "...", "explanation": "plain English", "examples": [{{"sr": "...", "en": "..."}}]}}],
  "phrases": [{{"sr": "...", "en": "..."}}],
  "pitfalls": ["..."],
  "sources": [{{"title": "...", "url": "..."}}]}}"""

DESIGN_PROMPT = """Design {n} lessons for a Serbian course (ekavian, Latin script, English-speaking learner, CEFR {level}).
Unit focus: {focus}{topic_line}

Research brief (use it; correct anything that is not standard Serbian):
{brief}

Words the learner already knows (reuse some for review; refer to them by their id):
{known}

Rules — follow all of them:
- Each lesson: 10-12 exercises, at least 4 different types, at most 7 new vocab items.
- Order inside a lesson: recognise (multipleChoice, Serbian prompt -> English options) -> recall (typing,
  English prompt -> Serbian answer) -> build sentences (wordBank) -> listening -> grammar (fillBlank).
- fillBlank drills the unit's grammar: options are 3 forms of the SAME word, one correct, sentence contains ___
  and ends with the English meaning in parentheses.
- wordBank: tiles = the answer's words plus 1-2 distractors; accepted = the answer in lowercase without punctuation.
- typing: list every acceptable Serbian variant in accepted (e.g. masculine and feminine forms, with and without the pronoun).
- listening: audioText is 1-6 Serbian words; accepted = [audioText].
- multipleChoice: 4 distinct options, exactly one correct.
- Serbian only in Latin script; standard ekavian; no slang; no names of real living people.
- Lesson titles in Serbian, short.

Exercise objects use these fields (others are ignored):
  multipleChoice: promptSr OR promptEn, options[4], correctIndex, vocabRefs
  typing:        promptEn, accepted[], vocabRefs
  wordBank:      promptEn, tiles[], accepted[1], vocabRefs
  listening:     audioText, accepted[1], vocabRefs
  fillBlank:     sentence, options[3], correctIndex, vocabRefs
New vocab items get keys "n1", "n2", ...; vocabRefs use those keys or the known ids above.

Return ONLY a JSON object:
{{"title": "Serbian unit title", "description": "one short Serbian line",
  "vocab": [{{"key": "n1", "sr": "...", "en": ["..."], "notes": "optional"}}],
  "lessons": [{{"title": "...", "exercises": [ ... ]}}]}}"""

REPAIR_PROMPT = """This unit JSON failed validation. Fix ONLY the listed problems and return the full corrected JSON object, nothing else.

Problems:
{errors}

JSON:
{payload}"""


# ---------- Claude calls ----------

def _client():
    import anthropic
    return anthropic.Anthropic()


def _text(blocks) -> str:
    return "".join(getattr(b, "text", "") for b in blocks if getattr(b, "type", "") == "text")


def research(focus: str, level: str, topic_line: str) -> tuple[dict, list[dict]]:
    """Claude + web search. Returns (brief, sources seen in search results)."""
    client = _client()
    messages = [{"role": "user", "content": RESEARCH_PROMPT.format(focus=focus, level=level, topic_line=topic_line)}]
    tools = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 8}]
    seen: dict[str, str] = {}
    content = []
    for _ in range(4):  # server-side search loops can pause; continue them
        resp = client.messages.create(model=MODEL, max_tokens=6000, messages=messages, tools=tools)
        content = resp.content
        for b in content:
            if getattr(b, "type", "") == "web_search_tool_result" and isinstance(getattr(b, "content", None), list):
                for r in b.content:
                    url = getattr(r, "url", None)
                    if url:
                        seen.setdefault(url, getattr(r, "title", url))
        if resp.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": content})
    brief = extract_json(_text(content))
    searched = [{"title": t, "url": u} for u, t in seen.items()]
    return brief, searched


def ask(prompt: str) -> str:
    resp = _client().messages.create(model=MODEL, max_tokens=12000, messages=[{"role": "user", "content": prompt}])
    return _text(resp.content)


def extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in model output")
    return json.loads(m.group(0))


# ---------- assembling the unit ----------

def assemble(draft: dict, unit_id: str, known: set[str]) -> dict:
    """Assigns stable ids (vocab, lessons, exercises) and remaps vocab keys. Pure function."""
    key_to_id = {}
    vocab = []
    for i, v in enumerate(draft.get("vocab", []), 1):
        vid = f"voc_{unit_id}_{i:02d}"
        key_to_id[str(v.get("key", f"n{i}"))] = vid
        item = {"id": vid, "sr": str(v.get("sr", "")).strip(), "en": [str(x) for x in v.get("en", [])]}
        if v.get("notes"):
            item["notes"] = str(v["notes"])
        vocab.append(item)
    lessons = []
    for li, lesson in enumerate(draft.get("lessons", []), 1):
        lid = f"{unit_id}_l{li}"
        exercises = []
        for ei, e in enumerate(lesson.get("exercises", []), 1):
            ex = {k: v for k, v in e.items() if k in {
                "type", "promptSr", "promptEn", "sentence", "audioText", "options",
                "correctIndex", "tiles", "accepted", "vocabRefs"}}
            ex["id"] = f"{lid}_e{ei:02d}"
            ex["vocabRefs"] = [key_to_id.get(str(r), str(r)) for r in e.get("vocabRefs", [])]
            if ex.get("type") == "wordBank" and ex.get("accepted"):
                ex["accepted"] = [ex["accepted"][0].lower().strip(" .,!?")]
            exercises.append({"id": ex.pop("id"), **ex})
        lessons.append({"id": lid, "title": str(lesson.get("title", f"Lekcija {li}")), "exercises": exercises})
    return {"unitId": unit_id, "vocab": vocab, "lessons": lessons}


def next_unit(kind: str, topic: str | None, course: dict) -> tuple[str, str, str | None]:
    """(unit id, file name, requiresUnit)."""
    units = course["units"]
    if kind == "core":
        nums = [int(u["id"][1:]) for u in units if u.get("kind", "core") == "core" and re.fullmatch(r"u\d+", u["id"])]
        n = max(nums, default=0) + 1
        return f"u{n:02d}", f"unit{n:02d}.json", (f"u{n - 1:02d}" if n > 1 else None)
    existing = [u["id"] for u in units if u["id"] == f"t_{topic}" or u["id"].startswith(f"t_{topic}_")]
    n = len(existing) + 1
    uid = f"t_{topic}" if n == 1 else f"t_{topic}_{n}"
    return uid, f"topic_{topic}{'' if n == 1 else f'_{n}'}.json", "u01"


def build(args, research_fn=research, ask_fn=ask) -> dict:
    course_path = CONTENT / "course.json"
    course = json.loads(course_path.read_text("utf-8"))
    unit_id, fname, requires = next_unit(args.kind, args.topic, course)
    topic_line = f"\nInterest topic: {args.topic}" if args.kind == "topic" else ""
    known = bundled_vocab()
    known_list = json.dumps(sorted(
        ({"id": v["id"], "sr": v["sr"]} for f in CONTENT.glob("*.json") if f.name != "course.json"
         for v in json.loads(f.read_text("utf-8")).get("vocab", [])), key=lambda x: x["id"])[:200], ensure_ascii=False)

    print(f"Researching: {args.focus} ({args.level}) …")
    brief, searched = research_fn(args.focus, args.level, topic_line)
    print(f"  brief: {len(brief.get('vocab', []))} words, {len(brief.get('grammar', []))} grammar points, "
          f"{len(searched)} pages seen")

    print("Designing lessons …")
    draft = extract_json(ask_fn(DESIGN_PROMPT.format(
        n=args.lessons, level=args.level, focus=args.focus, topic_line=topic_line,
        brief=json.dumps(brief, ensure_ascii=False), known=known_list)))
    unit = assemble(draft, unit_id, known)
    errs = validate_unit(unit, known, set(), fname)
    if errs:
        print(f"  {len(errs)} problem(s); asking for a repair …")
        draft = extract_json(ask_fn(REPAIR_PROMPT.format(errors="\n".join(errs[:40]),
                                                         payload=json.dumps(draft, ensure_ascii=False))))
        unit = assemble(draft, unit_id, known)
        errs = validate_unit(unit, known, set(), fname)
        if errs:
            raise SystemExit("Still invalid after repair:\n" + "\n".join(errs))

    (CONTENT / fname).write_text(json.dumps(unit, ensure_ascii=False, indent=2) + "\n", "utf-8")
    entry = {"id": unit_id, "title": str(draft.get("title") or args.focus)[:40], "cefr": args.level,
             "description": str(draft.get("description", ""))[:80], "requiresUnit": requires,
             "lessons": [l["id"] for l in unit["lessons"]], "kind": args.kind, "file": fname}
    if args.kind == "topic":
        entry["topics"] = [args.topic]
    course["units"].append(entry)
    course_path.write_text(json.dumps(course, ensure_ascii=False, indent=2) + "\n", "utf-8")

    SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    cited = brief.get("sources", []) or []
    lines = [f"# {unit_id}: {entry['title']}", "", f"Focus: {args.focus} · Level: {args.level}", "",
             "Drafted by tools/lessons/build_lessons.py. Check the Serbian before merging.", "", "## Sources", ""]
    urls = {s.get("url") for s in cited}
    lines += [f"- [{s.get('title') or s.get('url')}]({s.get('url')})" for s in cited if s.get("url")]
    lines += [f"- [{s['title']}]({s['url']}) (searched)" for s in searched if s["url"] not in urls][:30]
    lines += ["", "## Research brief", "", "```json", json.dumps(brief, ensure_ascii=False, indent=2), "```", ""]
    (SOURCES_DIR / f"{unit_id}.md").write_text("\n".join(lines), "utf-8")

    all_errs = validate_all()
    if all_errs:
        raise SystemExit("Course invalid after adding unit:\n" + "\n".join(all_errs))
    n_ex = sum(len(l["exercises"]) for l in unit["lessons"])
    print(f"Added {unit_id} ({fname}): {len(unit['lessons'])} lessons, {n_ex} exercises, {len(unit['vocab'])} new words")
    print(f"UNIT_ID={unit_id}")
    return entry


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["core", "topic"], required=True)
    ap.add_argument("--topic", help="topic id from topic_map.json (required for --kind topic)")
    ap.add_argument("--focus", required=True, help='what the unit teaches, e.g. "telling the time"')
    ap.add_argument("--level", default="A1", choices=["A1", "A2", "B1"])
    ap.add_argument("--lessons", type=int, default=3, choices=[2, 3, 4])
    args = ap.parse_args()
    if args.kind == "topic":
        topics = {t["id"] for t in json.loads((REPO / "app/src/main/assets/topics/topic_map.json").read_text("utf-8"))["topics"]}
        if args.topic not in topics:
            print(f"--topic must be one of: {', '.join(sorted(topics))}"); return 2
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set"); return 2
    build(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
