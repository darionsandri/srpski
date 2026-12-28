#!/usr/bin/env python3
"""Finds Serbian YouTube videos per interest topic and publishes them as Srpski video lessons.

  YOUTUBE_API_KEY=... ANTHROPIC_API_KEY=... \
  python tools/curate/curate.py --site ./site --topics sport,food --per-topic 3

--site is a checkout of this repo's `content` branch; commit and push it afterwards
(the curate GitHub Action does that for you). See tools/curate/README.md.
"""
from __future__ import annotations
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import youtube  # noqa: E402
from lessons import build_lesson  # noqa: E402
from packs import add_lessons, ensure_site, load_json, remove_video  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
MIN_SEC, MAX_SEC = 90, 25 * 60


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True, type=Path)
    ap.add_argument("--topics", default="sport,food,music,travel,film,tech",
                    help="comma-separated topic ids, or 'all'")
    ap.add_argument("--per-topic", type=int, default=3, help="new lessons to add per topic")
    ap.add_argument("--no-auto-captions", action="store_true", help="only use human-made captions")
    ap.add_argument("--dry-run", action="store_true", help="search and report, don't call Claude or write")
    ap.add_argument("--video", help="make a lesson from this one YouTube link or id (uses the first of --topics)")
    ap.add_argument("--remove", help="delete every lesson made from this YouTube link or id")
    ap.add_argument("--retry-skipped", action="store_true",
                    help="look again at videos skipped for captions (e.g. after a block)")
    args = ap.parse_args()

    topic_map = json.loads((REPO / "app/src/main/assets/topics/topic_map.json").read_text("utf-8"))
    labels = {t["id"]: t.get("labelSr") or t["label"] for t in topic_map["topics"]}
    ensure_site(args.site)

    if args.remove:
        vid = youtube.parse_video_id(args.remove)
        if not vid:
            print(f"Not a YouTube link or id: {args.remove}"); return 2
        changed = remove_video(args.site, vid)
        print(f"Removed lessons for {vid} from: {', '.join(changed)}" if changed else f"No lesson uses {vid}")
        return 0
    if args.video:
        return one_video(args, labels)

    yt_key = os.environ.get("YOUTUBE_API_KEY")
    if not yt_key:
        print("YOUTUBE_API_KEY is not set"); return 2
    if not args.dry_run and not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set"); return 2

    queries = json.loads((HERE / "topics.json").read_text("utf-8"))
    topics = list(labels) if args.topics == "all" else [t.strip() for t in args.topics.split(",") if t.strip()]

    seen_path = args.site / "state" / "seen.json"
    seen: dict = load_json(seen_path, {})
    if args.retry_skipped:
        seen = {k: v for k, v in seen.items() if v not in ("no serbian captions", "captions blocked")}
    report = []
    blocked = 0

    for topic in topics:
        if topic not in labels:
            print(f"! unknown topic {topic}"); continue
        added = 0
        lessons, vocab = [], []
        for manual_only in (True, False):
            if added >= args.per_topic:
                break
            for q in queries.get(topic, []):
                if added >= args.per_topic:
                    break
                try:
                    ids = youtube.search(yt_key, q, manual_captions_only=manual_only)
                except Exception as e:  # quota, network
                    print(f"! search failed for {q!r}: {e}"); continue
                fresh = [i for i in ids if i not in seen]
                for v in youtube.details(yt_key, fresh):
                    if added >= args.per_topic:
                        break
                    if not MIN_SEC <= v.duration_sec <= MAX_SEC:
                        seen[v.video_id] = "length"; continue
                    if v.audio_lang and not v.audio_lang.startswith(("sr", "sh")):
                        seen[v.video_id] = f"lang:{v.audio_lang}"; continue
                    try:
                        tr = youtube.fetch_transcript(v.video_id, allow_auto=not args.no_auto_captions)
                    except youtube.CaptionsBlocked as e:
                        seen[v.video_id] = "captions blocked"; blocked += 1
                        print(f"! YouTube blocked the caption request for {v.video_id} ({e})")
                        continue
                    if tr is None:
                        seen[v.video_id] = "no serbian captions"; continue
                    if args.dry_run:
                        print(f"  would use {v.video_id} {v.title!r} ({len(tr.segments)} caption lines)")
                        added += 1; continue
                    lesson_id = f"v_{topic}_{v.video_id}".replace("-", "_")
                    try:
                        lesson, vv, rejected = build_lesson(v, tr, topic, lesson_id)
                    except Exception as e:
                        seen[v.video_id] = f"llm error: {e}"[:200]; continue
                    if lesson is None:
                        seen[v.video_id] = "rejected: " + "; ".join(rejected)[:300]; continue
                    lessons.append(lesson); vocab.extend(vv)
                    seen[v.video_id] = "ok"
                    added += 1
                    print(f"  + {topic}: {lesson['title']} — {len(lesson['exercises'])} exercises")
        if lessons and not args.dry_run:
            summary = add_lessons(args.site, topic, labels[topic], lessons, vocab)
            report.append(f"{topic}: +{len(lessons)} (pack v{summary['version']})")
        else:
            report.append(f"{topic}: +{added if args.dry_run else 0}")
    if not args.dry_run:
        seen_path.write_text(json.dumps(seen, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print("\n".join(report))
    if blocked:
        print(f"\n{blocked} caption request(s) were blocked by YouTube. This happens from cloud servers; "
              "run curation from a home connection instead (see tools/curate/README.md).")
    return 0


def one_video(args, labels: dict) -> int:
    """Builds a lesson from a single video you picked. Needs ANTHROPIC_API_KEY; YOUTUBE_API_KEY
    is optional (adds the real title and length)."""
    vid = youtube.parse_video_id(args.video)
    topic = (args.topics or "").split(",")[0].strip()
    if not vid:
        print(f"Not a YouTube link or id: {args.video}"); return 2
    if topic not in labels:
        print(f"--topics must name one of: {', '.join(labels)}"); return 2
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set"); return 2
    yt_key = os.environ.get("YOUTUBE_API_KEY")
    found = youtube.details(yt_key, [vid]) if yt_key else []
    if yt_key and not found:
        print("That video can't be embedded in apps (or doesn't exist), so it can't become a lesson."); return 1
    video = found[0] if found else youtube.Video(vid, vid, "", duration_sec=0)
    tr = youtube.fetch_transcript(vid, allow_auto=not args.no_auto_captions)
    if tr is None:
        print("No Serbian captions found for this video (human or auto-generated)."); return 1
    lesson_id = f"v_{topic}_{vid}".replace("-", "_")
    lesson, vocab, rejected = build_lesson(video, tr, topic, lesson_id)
    if lesson is None:
        print("Couldn't build a reliable lesson:\n  " + "\n  ".join(rejected)); return 1
    summary = add_lessons(args.site, topic, labels[topic], [lesson], vocab)
    seen_path = args.site / "state" / "seen.json"
    seen = load_json(seen_path, {}); seen[vid] = "ok (manual)"
    seen_path.write_text(json.dumps(seen, ensure_ascii=False, indent=1) + "\n", "utf-8")
    kinds = sorted({e["type"] for e in lesson["exercises"]})
    print(f"+ {lesson['title']} — {len(lesson['exercises'])} exercises ({', '.join(kinds)}) "
          f"in pack {summary['id']} v{summary['version']}")
    if rejected:
        print("  skipped: " + "; ".join(rejected))
    return 0


if __name__ == "__main__":
    sys.exit(main())
