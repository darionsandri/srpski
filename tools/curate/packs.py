"""Writes content packs in the format app/src/main/java/.../data/ContentSync.kt installs.

Layout under the site directory (the repo's `content` branch):
  packs/index.json                      PackIndex
  packs/yt-<topic>/manifest.json        PackManifest (sha256 in index is of these bytes)
  packs/yt-<topic>/unit.json            UnitContentFile
  state/seen.json                       video ids already processed (accepted or rejected)
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

RAW_BASE = "https://raw.githubusercontent.com/darionsandri/srpski/content"
MAX_LESSONS_PER_PACK = 20


def _dump(obj) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def load_json(path: Path, default):
    return json.loads(path.read_text("utf-8")) if path.exists() else default


def add_lessons(site: Path, topic: str, topic_label_sr: str, lessons: list[dict], vocab: list[dict],
                raw_base: str = RAW_BASE) -> dict:
    """Appends lessons to the topic's video pack (newest first, capped), bumps its version,
    rewrites manifest + unit, and updates index.json. Returns the new PackSummary."""
    pack_id = f"yt-{topic}"
    unit_id = f"v_{topic}"
    pack_dir = site / "packs" / pack_id
    pack_dir.mkdir(parents=True, exist_ok=True)

    unit_file = load_json(pack_dir / "unit.json", {"unitId": unit_id, "vocab": [], "lessons": []})
    old_ids = {l["id"] for l in unit_file["lessons"]}
    new_lessons = [l for l in lessons if l["id"] not in old_ids]
    merged = (new_lessons + unit_file["lessons"])[:MAX_LESSONS_PER_PACK]
    keep_vocab_ids = {r for l in merged for e in l["exercises"] for r in e.get("vocabRefs", [])}
    vocab_by_id = {v["id"]: v for v in unit_file["vocab"] + vocab}
    unit_file = {
        "unitId": unit_id,
        "vocab": [v for vid, v in vocab_by_id.items() if vid in keep_vocab_ids],
        "lessons": merged,
    }
    (pack_dir / "unit.json").write_bytes(_dump(unit_file))

    index_path = site / "packs" / "index.json"
    index = load_json(index_path, {"schemaVersion": 1, "packs": []})
    prev = next((p for p in index["packs"] if p["id"] == pack_id), None)
    version = (prev["version"] + 1) if prev else 1

    manifest = {
        "id": pack_id,
        "version": version,
        "title": f"Video: {topic_label_sr}",
        "units": [{
            "id": unit_id,
            "title": f"Gledaj i uči: {topic_label_sr}",
            "cefr": "A2",
            "description": "Kratki snimci sa YouTube-a, sa vežbama",
            "requiresUnit": None,
            "lessons": [l["id"] for l in merged],
            "kind": "video",
            "topics": [topic],
        }],
        "unitFiles": ["unit.json"],
    }
    manifest_bytes = _dump(manifest)
    (pack_dir / "manifest.json").write_bytes(manifest_bytes)

    summary = {
        "id": pack_id,
        "title": manifest["title"],
        "cefr": "A2",
        "version": version,
        "sizeBytes": len(manifest_bytes) + (pack_dir / "unit.json").stat().st_size,
        "sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "requires": [],
        "minAppVersion": 1,
        "url": f"{raw_base}/packs/{pack_id}/manifest.json",
        "topics": [topic],
    }
    index["packs"] = [p for p in index["packs"] if p["id"] != pack_id] + [summary]
    index["packs"].sort(key=lambda p: p["id"])
    index_path.write_bytes(_dump(index))
    return summary


def ensure_site(site: Path) -> None:
    (site / "packs").mkdir(parents=True, exist_ok=True)
    (site / "state").mkdir(parents=True, exist_ok=True)
    if not (site / "packs" / "index.json").exists():
        (site / "packs" / "index.json").write_bytes(_dump({"schemaVersion": 1, "packs": []}))


def remove_video(site: Path, video_id: str) -> list[str]:
    """Deletes every lesson built from [video_id] and republishes the affected packs."""
    changed = []
    for pack_dir in sorted((site / "packs").glob("yt-*")):
        unit_path, manifest_path = pack_dir / "unit.json", pack_dir / "manifest.json"
        if not unit_path.exists() or not manifest_path.exists():
            continue
        unit = load_json(unit_path, {})
        keep = [l for l in unit.get("lessons", [])
                if not any(e.get("youtubeId") == video_id for e in l.get("exercises", []))]
        if len(keep) == len(unit.get("lessons", [])):
            continue
        unit["lessons"] = keep
        unit_path.write_bytes(_dump(unit))
        topic = pack_dir.name.removeprefix("yt-")
        label = load_json(manifest_path, {}).get("title", topic).removeprefix("Video: ")
        add_lessons(site, topic, label, [], [])
        changed.append(pack_dir.name)
    return changed
