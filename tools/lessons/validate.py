#!/usr/bin/env python3
"""Validates Srpski lesson content (stdlib only, so CI can run it without installs).

  python tools/lessons/validate.py            # every bundled unit + course.json
  python tools/lessons/validate.py some.json  # one unit file (plus the bundled vocab it may reference)

Rules (shared by hand-written, researched and video lessons):
- ids unique across all units; every vocabRef points at a known vocab id
- Serbian fields in Latin script only (no Cyrillic)
- multipleChoice/fillBlank: 2-6 distinct options, valid correctIndex
- wordBank: every word of the accepted answer is an available tile
- typing/listening/video answers: non-empty accepted list; listening accepted == audioText
- video exercises: youtubeId and 0 <= startSec < endSec; videoWatch segments at most 5 minutes
- lesson size 6-15 exercises; at least 3 exercise types per lesson (video lessons: 2)
- course.json units point at existing files and lessons
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONTENT = REPO / "app/src/main/assets/content"
TYPES = {"multipleChoice", "fillBlank", "wordBank", "typing", "listening",
         "videoTranslate", "videoGist", "videoCloze", "videoWatch", "videoQuestion"}
SERBIAN_FIELDS = ("promptSr", "sentence", "audioText", "transcriptSr")


def has_cyrillic(s: str) -> bool:
    return any("\u0400" <= ch <= "\u04FF" for ch in s)


def _norm(s: str) -> str:
    return " ".join(s.lower().replace(",", " ").replace(".", " ").replace("?", " ").replace("!", " ").split())


def validate_unit(unit: dict, known_vocab: set[str], seen_ids: set[str], where: str = "") -> list[str]:
    errs: list[str] = []
    w = where or unit.get("unitId", "?")
    vocab_ids = set()
    for v in unit.get("vocab", []):
        vid = v.get("id")
        if not vid or not v.get("sr") or not v.get("en"):
            errs.append(f"{w}: vocab item missing id/sr/en: {v}")
            continue
        if vid in seen_ids or vid in vocab_ids:
            errs.append(f"{w}: duplicate vocab id {vid}")
        vocab_ids.add(vid)
        if has_cyrillic(v["sr"]):
            errs.append(f"{w}: Cyrillic in vocab {vid}")
    refs_ok = known_vocab | vocab_ids
    for lesson in unit.get("lessons", []):
        lid = lesson.get("id")
        if not lid or lid in seen_ids:
            errs.append(f"{w}: missing or duplicate lesson id {lid}")
        seen_ids.add(lid)
        exs = lesson.get("exercises", [])
        is_video = any(e.get("type", "").startswith("video") for e in exs)
        if not (2 if is_video else 6) <= len(exs) <= 15:
            errs.append(f"{w}/{lid}: {len(exs)} exercises (want {'2' if is_video else '6'}-15)")
        if len({e.get('type') for e in exs}) < (2 if is_video else 3):
            errs.append(f"{w}/{lid}: too few exercise types")
        for e in exs:
            eid = e.get("id", "?")
            where_e = f"{w}/{lid}/{eid}"
            if eid in seen_ids:
                errs.append(f"{where_e}: duplicate exercise id")
            seen_ids.add(eid)
            t = e.get("type")
            if t not in TYPES:
                errs.append(f"{where_e}: unknown type {t}"); continue
            for r in e.get("vocabRefs", []):
                if r not in refs_ok:
                    errs.append(f"{where_e}: unknown vocabRef {r}")
            for f in SERBIAN_FIELDS:
                if e.get(f) and has_cyrillic(e[f]):
                    errs.append(f"{where_e}: Cyrillic in {f}")
            if any(has_cyrillic(a) for a in e.get("accepted", [])):
                errs.append(f"{where_e}: Cyrillic in accepted")
            if t in ("multipleChoice", "fillBlank", "videoGist", "videoQuestion"):
                opts, ci = e.get("options", []), e.get("correctIndex")
                if not 2 <= len(opts) <= 6 or len(set(opts)) != len(opts):
                    errs.append(f"{where_e}: options must be 2-6 distinct values")
                if not isinstance(ci, int) or not 0 <= ci < len(opts):
                    errs.append(f"{where_e}: bad correctIndex")
                if t == "fillBlank" and "___" not in e.get("sentence", ""):
                    errs.append(f"{where_e}: fillBlank sentence needs ___")
                if t == "multipleChoice" and not (e.get("promptSr") or e.get("promptEn")):
                    errs.append(f"{where_e}: missing prompt")
            if t in ("wordBank", "typing", "listening", "videoTranslate", "videoCloze"):
                if not e.get("accepted"):
                    errs.append(f"{where_e}: empty accepted")
            if t == "wordBank":
                tiles = [x.lower() for x in e.get("tiles", [])]
                for word in _norm(e.get("accepted", [""])[0]).split():
                    if word not in tiles:
                        errs.append(f"{where_e}: answer word {word!r} is not a tile")
            if t == "typing" and not e.get("promptEn") and not e.get("promptSr"):
                errs.append(f"{where_e}: missing prompt")
            if t == "listening":
                if not e.get("audioText"):
                    errs.append(f"{where_e}: listening needs audioText")
                elif _norm(e["audioText"]) not in [_norm(a) for a in e.get("accepted", [])]:
                    errs.append(f"{where_e}: listening accepted must include audioText")
            if t.startswith("video"):
                s, en = e.get("startSec"), e.get("endSec")
                if not e.get("youtubeId") or not isinstance(s, int) or not isinstance(en, int) or not 0 <= s < en:
                    errs.append(f"{where_e}: bad video reference/timestamps")
                elif t == "videoWatch" and en - s > 300:
                    errs.append(f"{where_e}: watch segment longer than 5 minutes")
            if t == "videoQuestion" and not (e.get("promptSr") or e.get("promptEn")):
                errs.append(f"{where_e}: missing question")
    return errs


def bundled_vocab(exclude: Path | None = None) -> set[str]:
    ids = set()
    for f in CONTENT.glob("*.json"):
        if f.name == "course.json" or (exclude and f.resolve() == exclude.resolve()):
            continue
        ids |= {v["id"] for v in json.loads(f.read_text("utf-8")).get("vocab", [])}
    return ids


def validate_all() -> list[str]:
    errs: list[str] = []
    course = json.loads((CONTENT / "course.json").read_text("utf-8"))
    vocab = bundled_vocab()
    seen: set[str] = set()
    lessons_by_unit: dict[str, set[str]] = {}
    for u in course["units"]:
        fname = u.get("file") or f"unit{u['id'].removeprefix('u')}.json"
        path = CONTENT / fname
        if not path.exists():
            errs.append(f"course.json: {u['id']} points at missing {fname}"); continue
        data = json.loads(path.read_text("utf-8"))
        errs += validate_unit(data, vocab, seen, fname)
        lessons_by_unit[u["id"]] = {l["id"] for l in data["lessons"]}
        for lid in u["lessons"]:
            if lid not in lessons_by_unit[u["id"]]:
                errs.append(f"course.json: {u['id']} lists lesson {lid} not in {fname}")
    ids = {u["id"] for u in course["units"]}
    for u in course["units"]:
        if u.get("requiresUnit") and u["requiresUnit"] not in ids:
            errs.append(f"course.json: {u['id']} requires unknown unit {u['requiresUnit']}")
    return errs


def main(argv: list[str]) -> int:
    if argv:
        errs = []
        for p in argv:
            path = Path(p)
            errs += validate_unit(json.loads(path.read_text("utf-8")), bundled_vocab(exclude=path), set(), path.name)
    else:
        errs = validate_all()
    for e in errs:
        print("✗", e)
    print("OK" if not errs else f"{len(errs)} problem(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
