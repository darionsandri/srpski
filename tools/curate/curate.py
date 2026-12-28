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
from packs import add_lessons, ensure_site, load_json  # noqa: E402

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
    args = ap.parse_args()

    yt_key = os.environ.get("YOUTUBE_API_KEY")
    if not yt_key:
        print("YOUTUBE_API_KEY is not set"); return 2
    if not args.dry_run and not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set"); return 2

    queries = json.loads((HERE / "topics.json").read_text("utf-8"))
    topic_map = json.loads((REPO / "app/src/main/assets/topics/topic_map.json").read_text("utf-8"))
    labels = {t["id"]: t.get("labelSr") or t["label"] for t in topic_map["topics"]}
    topics = list(labels) if args.topics == "all" else [t.strip() for t in args.topics.split(",") if t.strip()]

    ensure_site(args.site)
    seen_path = args.site / "state" / "seen.json"
    seen: dict = load_json(seen_path, {})
    report = []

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
                    if v.audio_lang and not v.audio_lang.startswith("sr"):
                        seen[v.video_id] = f"lang:{v.audio_lang}"; continue
                    tr = youtube.fetch_transcript(v.video_id, allow_auto=not args.no_auto_captions)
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
