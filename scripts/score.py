"""Score images by detector disagreement and choose the formula on dev only.

Usage (from repo root): python scripts/score.py   # writes artifacts/dev_tuning.csv

Scoring uses predictions only. Labels are read only from work/dev_gt.json, and
only to compare formulas. This script never opens pool labels.
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from matching import iou, load_predictions, missed_small_persons

SPLIT = Path("artifacts/split.csv")
PREDS_M0 = Path("artifacts/preds_m0.csv")
PREDS_HELPER = Path("artifacts/preds_helper.csv")
DEV_GT = Path("work/dev_gt.json")
TUNING = Path("artifacts/dev_tuning.csv")

CONF_M0, CONF_LOW, IOU_MATCH = 0.30, 0.05, 0.50
H_MIN, H_MAX = 8, 32  # small person: H_MIN <= height < H_MAX, original pixels
TOP_MAIN, TOP_TIE = 13, 25


def is_small(box):
    return H_MIN <= box[3] - box[1] < H_MAX


def load_preds(path):
    """Return {sample_id: [(conf, x1, y1, x2, y2), ...]}."""
    preds = defaultdict(list)
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            preds[r["sample_id"]].append(
                tuple(float(r[c]) for c in ("conf", "x1", "y1", "x2", "y2")))
    return preds


def load_ids(role):
    with open(SPLIT, encoding="utf-8", newline="") as f:
        return sorted(r["sample_id"] for r in csv.DictReader(f) if r["role"] == role)


def candidate_confs(m0, helper):
    """Confidences of small-person candidates that M0 does not report at CONF_M0."""
    confident = [p[1:] for p in m0 if p[0] >= CONF_M0]
    disagreement = [p[0] for p in helper if p[0] >= CONF_LOW and is_small(p[1:])
                    and all(iou(p[1:], c) < IOU_MATCH for c in confident)]
    low_conf = [p[0] for p in m0 if CONF_LOW <= p[0] < CONF_M0 and is_small(p[1:])]
    return disagreement + low_conf


def noisy_or(confs):
    miss = 1.0
    for c in confs:
        miss *= 1.0 - c
    return 1.0 - miss


# Order matters: on a full tie the first formula wins.
FORMULAS = {"max": lambda c: max(c, default=0.0), "sum": sum, "noisy_or": noisy_or}


def rank_images(sample_ids, formula, m0, helper):
    """Return [(sample_id, score)], highest score first, ties by sample_id."""
    scored = [(s, round(float(FORMULAS[formula](sorted(
        candidate_confs(m0.get(s, []), helper.get(s, []))))), 6)) for s in sample_ids]
    return sorted(scored, key=lambda x: (-x[1], x[0]))


def dev_failures():
    """Dev images with at least one missed small person, using the shared matcher."""
    data = json.loads(DEV_GT.read_text(encoding="utf-8"))
    gt = defaultdict(list)
    for ann in data["annotations"]:
        gt[f"coco-{ann['image_id']:012d}"].append(ann)
    preds = load_predictions(PREDS_M0, SPLIT)
    return {s for s in load_ids("dev")
            if missed_small_persons(gt[s], preds[s], CONF_M0, IOU_MATCH, H_MIN, H_MAX)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=TUNING)
    args = ap.parse_args()
    m0, helper = load_preds(PREDS_M0), load_preds(PREDS_HELPER)
    dev = load_ids("dev")
    failures = dev_failures()
    print(f"Dev images with target failure: {len(failures)}/{len(dev)}")

    rows = []
    for formula in FORMULAS:
        order = [s for s, _ in rank_images(dev, formula, m0, helper)]
        hits = {n: sum(s in failures for s in order[:n]) for n in (TOP_MAIN, TOP_TIE)}
        rows.append((formula, hits[TOP_MAIN], hits[TOP_TIE]))
    # max() keeps the first best row, so a full tie falls back to "max"
    chosen = max(rows, key=lambda r: (r[1], r[2]))[0]

    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["formula", f"hits_at_{TOP_MAIN}", f"p_at_{TOP_MAIN}",
                    f"hits_at_{TOP_TIE}", f"p_at_{TOP_TIE}",
                    "dev_failures", "dev_images", "chosen"])
        for formula, a, b in rows:
            w.writerow([formula, a, f"{a / TOP_MAIN:.4f}", b, f"{b / TOP_TIE:.4f}",
                        len(failures), len(dev), str(formula == chosen).lower()])
            print(f"{formula:9s} P@{TOP_MAIN}={a}/{TOP_MAIN}  P@{TOP_TIE}={b}/{TOP_TIE}")
    print(f"Chosen: {chosen}")


if __name__ == "__main__":
    main()
