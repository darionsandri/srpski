#!/usr/bin/env python3
"""Measures what the Srpski course teaches against how Serbian is actually used.

  python tools/lessons/coverage.py                 # markdown report
  python tools/lessons/coverage.py --json          # machine-readable (for the course-studio skill)
  python tools/lessons/coverage.py --packs ../site # include downloaded video packs (content branch checkout)

Measures (stdlib only):
  frequency   share of the top 100/500/1000/2000/5000 Serbian word forms the course uses, and
              "speech coverage": the share of running words in everyday speech (subtitle corpus)
              made up of forms the course teaches — a proxy for how much of a conversation you'd recognise
  everyday    each vocab item as core (top 2,000), common (2,001–10,000) or niche (rarer / not found)
  pos         nouns / verbs / adjectives / other, from the vocab "pos" field or a suffix heuristic
  topics      lessons per interest topic and how evenly they're spread
  grammar     an A1–B1 Serbian grammar checklist, ticked from grammarRefs and lesson text
  practice    receptive vs productive exercises, and the exercise-type mix
  gaps        the most frequent everyday words the course doesn't use yet
Word forms, not lemmas: "kafu" and "kafa" count separately, so coverage is a lower bound.
"""
from __future__ import annotations
import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from validate import CONTENT, REPO  # noqa: E402

FREQ_FILE = HERE / "data/sr_freq_10k.tsv"
TOPIC_MAP = REPO / "app/src/main/assets/topics/topic_map.json"

_CYR = dict(zip("абвгдђежзијклљмнњопрстћуфхцчџш",
                ["a", "b", "v", "g", "d", "đ", "e", "ž", "z", "i", "j", "k", "l", "lj", "m", "n", "nj", "o",
                 "p", "r", "s", "t", "ć", "u", "f", "h", "c", "č", "dž", "š"]))
WORD = re.compile(r"[a-zčćšžđ]+")

# Ordered roughly as Serbian is usually taught. Each item: id, label, level, regex over lesson text.
GRAMMAR = [
    ("biti_present", "biti (sam, si, je…) present", "A1", r"\b(sam|si|smo|ste|su)\b"),
    ("noun_gender", "noun gender & adjective agreement", "A1", r"gr_adj|agreement"),
    ("present_tense", "present tense of regular verbs", "A1", r"\b\w+(am|im|em)\b"),
    ("negation", "negation (ne, nisam, nemam)", "A1", r"\b(nisam|nije|nemam|nema|ne)\b"),
    ("questions", "questions (da li, šta, gde, kako, koliko)", "A1", r"\b(da li|šta|gde|kako|koliko|kada|zašto)\b"),
    ("accusative", "accusative (direct object)", "A1", r"gr_acc"),
    ("locative", "locative (u/na + place)", "A1", r"gr_loc|\b(u gradu|u školi|na poslu|u kući|u beogradu)\b"),
    ("numbers", "numbers and counting", "A1", r"\b(jedan|dva|tri|četiri|pet|deset|sto)\b"),
    ("possessives", "possessives (moj, tvoj, njegov…)", "A1", r"\b(moj|moja|moje|tvoj|tvoja|njegov|njen)\b"),
    ("genitive", "genitive (od, iz, bez, quantity)", "A2", r"gr_gen|\b(od|iz|bez|puno|malo)\b"),
    ("past_tense", "past tense (perfekat)", "A2", r"gr_past|\b\w+(ao|la|lo|li|le) (sam|si|je|smo|ste|su)\b|\b(sam|si|smo|ste|su) (?!(hvala|mala|mali|bela|beli|cela|celi|sela|zli|dobro)\b)\w+(ao|io|eo|ala|ila|ela|ali|ili|eli)\b"),
    ("future", "future tense (ću, ćeš…)", "A2", r"gr_fut|\b(ću|ćeš|će|ćemo|ćete)\b"),
    ("aspect", "verb aspect (perfective/imperfective)", "A2", r"gr_aspect"),
    ("dative", "dative (meni, tebi, give to)", "A2", r"gr_dat|\b(meni|tebi|njemu|njoj|mi je|ti je)\b"),
    ("instrumental", "instrumental (sa, s + noun)", "A2", r"gr_ins|\b(sa|s) \w+(om|em|om)\b"),
    ("reflexive", "reflexive verbs (se)", "A2", r"\b\w+ se\b|\bse \w+"),
    ("clitic_order", "clitic word order", "A2", r"gr_clitic"),
    ("modal", "modal verbs (moći, morati, hteti, smeti)", "A2", r"\b(mogu|moraš|moram|hoću|želim|smem)\b"),
    ("vocative", "vocative", "B1", r"gr_voc"),
    ("conditional", "conditional (bih, bi…)", "B1", r"\b(bih|bismo|biste)\b"),
    ("imperative", "imperative", "B1", r"gr_imp|\b(idi|dođi|reci|daj|uzmi|sedi)\b"),
]

RECEPTIVE = {"multipleChoice", "listening", "videoGist", "videoWatch", "videoQuestion"}
PRODUCTIVE = {"typing", "wordBank", "fillBlank", "videoTranslate", "videoCloze"}


def latin(s: str) -> str:
    return "".join(_CYR.get(ch, _CYR.get(ch.lower(), ch)) for ch in s)


def words(s: str) -> list[str]:
    return WORD.findall(latin(s.lower()))


def load_freq() -> list[tuple[str, int]]:
    out = []
    for line in FREQ_FILE.read_text("utf-8").splitlines():
        if line.startswith("#") or "\t" not in line:
            continue
        w, c = line.split("\t")
        out.append((w, int(c)))
    return out


def load_units(packs: Path | None) -> list[tuple[dict, dict]]:
    """[(unit meta, unit content)] for bundled units and optional downloaded packs."""
    course = json.loads((CONTENT / "course.json").read_text("utf-8"))
    units = []
    for u in course["units"]:
        f = CONTENT / (u.get("file") or f"unit{u['id'].removeprefix('u')}.json")
        if f.exists():
            units.append((u, json.loads(f.read_text("utf-8"))))
    if packs:
        for man in sorted((packs / "packs").glob("*/manifest.json")):
            m = json.loads(man.read_text("utf-8"))
            for meta, fname in zip(m.get("units", []), m.get("unitFiles", [])):
                p = man.parent / fname
                if p.exists():
                    units.append((meta, json.loads(p.read_text("utf-8"))))
    return units


def serbian_text(unit: dict) -> list[str]:
    """Every Serbian string a learner sees, hears or produces."""
    out = [v["sr"] for v in unit.get("vocab", [])]
    for lesson in unit.get("lessons", []):
        for e in lesson.get("exercises", []):
            t = e.get("type")
            for f in ("promptSr", "audioText", "transcriptSr"):
                if e.get(f):
                    out.append(e[f])
            if e.get("sentence"):
                out.append(re.sub(r"\(.*?\)", " ", e["sentence"]))  # drop the English gloss
            if t in ("wordBank", "fillBlank"):
                out += e.get("tiles", []) + e.get("options", [])
            if t == "multipleChoice" and e.get("promptEn"):
                out += e.get("options", [])  # English prompt -> Serbian options
            if t in ("wordBank", "listening", "videoTranslate", "videoCloze") or \
                    (t == "typing" and e.get("promptEn") and not e.get("promptSr")):
                out += e.get("accepted", [])
    return out


def guess_pos(item: dict) -> str:
    pos = (item.get("pos") or "").lower()
    if pos:
        return {"n": "noun", "v": "verb", "adj": "adjective", "a": "adjective"}.get(pos, pos)
    sr = item["sr"].lower().split()
    if len(sr) > 1:
        return "phrase"
    w = sr[0] if sr else ""
    if re.search(r"(ti|ći)$", w) or re.search(r"(am|im|em|ujem)$", w):
        return "verb"
    if re.search(r"(ski|ska|sko|čki|an|na|no|ni|av|ava|ovo|ivo|ljiv|ljiva|ljivo|ljivi)$", w) and len(w) > 4:
        return "adjective"
    if w in {"da", "ne", "i", "ili", "ali", "u", "na", "sa", "za", "od", "do", "iz", "kako", "gde", "šta",
             "kada", "zašto", "koliko", "ovde", "tamo", "sada", "danas", "sutra", "juče", "molim", "hvala"}:
        return "function"
    return "noun"


def analyse(packs: Path | None = None) -> dict:
    freq = load_freq()
    rank = {w: i + 1 for i, (w, _) in enumerate(freq)}
    total = sum(c for _, c in freq)
    units = load_units(packs)
    topic_labels = {t["id"]: t.get("labelSr") or t["label"]
                    for t in json.loads(TOPIC_MAP.read_text("utf-8"))["topics"]}

    forms: Counter = Counter()
    vocab, exercises, lessons = [], [], 0
    topic_lessons: Counter = Counter()
    blob_parts = []
    for meta, unit in units:
        for s in serbian_text(unit):
            forms.update(words(s))
            blob_parts.append(s.lower())
        vocab += unit.get("vocab", [])
        for lesson in unit.get("lessons", []):
            lessons += 1
            exercises += lesson.get("exercises", [])
            blob_parts += [r for e in lesson.get("exercises", []) for r in e.get("grammarRefs", [])]
            for t in meta.get("topics", []) or ["core"]:
                topic_lessons[t] += 1
    known = set(forms)
    blob = latin(" ".join(blob_parts))

    bands = {}
    for n in (100, 500, 1000, 2000, 5000):
        top = [w for w, _ in freq[:n]]
        bands[f"top{n}"] = round(100 * sum(w in known for w in top) / n, 1)
    speech = round(100 * sum(c for w, c in freq if w in known) / total, 1)

    tiers = Counter()
    for v in vocab:
        ws = words(v["sr"])
        r = min((rank.get(w, 10**9) for w in ws), default=10**9) if ws else 10**9
        tiers["core" if r <= 2000 else "common" if r <= 10000 else "niche"] += 1
    pos = Counter(guess_pos(v) for v in vocab)

    interest = {t: topic_lessons.get(t, 0) for t in topic_labels}
    present = [n for n in interest.values() if n]
    evenness = 0.0
    if len(present) > 1:
        p = [n / sum(present) for n in present]
        evenness = round(-sum(x * math.log(x) for x in p) / math.log(len(topic_labels)), 2)

    grammar = [{"id": g, "label": label, "level": lvl, "covered": bool(re.search(rx, blob))}
               for g, label, lvl, rx in GRAMMAR]
    types = Counter(e.get("type") for e in exercises)
    rec = sum(n for t, n in types.items() if t in RECEPTIVE)
    prod = sum(n for t, n in types.items() if t in PRODUCTIVE)
    stop = {"da", "je", "ne", "se", "i", "u", "to", "sam", "na", "ti", "mi", "za", "si", "li"}
    gaps = [w for w, _ in freq[:600] if w not in known and w not in stop and len(w) > 1][:40]

    return {
        "size": {"units": len(units), "lessons": lessons, "exercises": len(exercises),
                 "vocab_items": len(vocab), "distinct_forms": len(known)},
        "frequency_coverage_pct": bands,
        "speech_coverage_pct": speech,
        "vocab_tiers": dict(tiers),
        "pos": dict(pos),
        "topic_lessons": {topic_labels.get(t, t): n for t, n in interest.items()},
        "core_lessons": topic_lessons.get("core", 0),
        "topic_evenness": evenness,
        "grammar": grammar,
        "exercise_types": dict(types),
        "receptive_vs_productive": {"receptive": rec, "productive": prod},
        "top_missing_words": gaps,
    }


def report(a: dict) -> str:
    s = a["size"]
    f = a["frequency_coverage_pct"]
    tiers = a["vocab_tiers"]
    nv = max(1, sum(tiers.values()))
    pos = a["pos"]
    npos = max(1, sum(pos.values()))
    g_done = [g for g in a["grammar"] if g["covered"]]
    g_next = [g for g in a["grammar"] if not g["covered"]]
    rp = a["receptive_vs_productive"]
    lines = [
        "# Srpski course coverage", "",
        f"{s['units']} units · {s['lessons']} lessons · {s['exercises']} exercises · "
        f"{s['vocab_items']} vocab items · {s['distinct_forms']} distinct word forms", "",
        "## Everyday Serbian", "",
        f"- Speech coverage: **{a['speech_coverage_pct']}%** of running words in everyday speech are forms the course uses.",
        "- Top-N most frequent forms used by the course: " +
        ", ".join(f"top {k[3:]}: {v}%" for k, v in f.items()), "",
        "## Vocabulary profile", "",
        f"- Everyday vs niche: core {100 * tiers.get('core', 0) // nv}% · common {100 * tiers.get('common', 0) // nv}% · "
        f"niche {100 * tiers.get('niche', 0) // nv}% (target at A1–A2: core ≥ 70%, niche ≤ 10%)",
        "- Parts of speech (estimated where untagged): " +
        ", ".join(f"{k} {100 * v // npos}%" for k, v in sorted(pos.items(), key=lambda x: -x[1])), "",
        "## Topics", "",
        f"- Core path lessons: {a['core_lessons']}",
        "- Interest lessons: " + ", ".join(f"{k} {v}" for k, v in a["topic_lessons"].items() if v) +
        f" · none yet: {', '.join(k for k, v in a['topic_lessons'].items() if not v)}",
        f"- Evenness across all topics (0–1): {a['topic_evenness']}", "",
        "## Grammar", "",
        f"- Covered ({len(g_done)}/{len(a['grammar'])}): " + ", ".join(g["label"] for g in g_done),
        "- Next in sequence: " + ", ".join(f"{g['label']} ({g['level']})" for g in g_next[:5]), "",
        "## Practice balance", "",
        f"- Receptive {rp['receptive']} vs productive {rp['productive']} (aim for at least as much production as recognition)",
        "- Types: " + ", ".join(f"{k} {v}" for k, v in sorted(a["exercise_types"].items(), key=lambda x: -x[1])), "",
        "## Most frequent words not taught yet", "",
        ", ".join(a["top_missing_words"]), "",
        "Forms, not lemmas: coverage is a lower bound. Frequencies: OpenSubtitles via hermitdave/FrequencyWords.",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--packs", type=Path, help="checkout of the content branch, to include video packs")
    args = ap.parse_args()
    a = analyse(args.packs)
    print(json.dumps(a, ensure_ascii=False, indent=2) if args.json else report(a))
    return 0


if __name__ == "__main__":
    sys.exit(main())
