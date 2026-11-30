"""Build the locked baseline and proposed lists. Never reads any label file.

Usage (from repo root):
  python scripts/select_images.py           # write artifacts/selection_locked.csv
  python scripts/select_images.py --check   # rebuild in memory and compare (demo)

K and the baseline seed come from submission.json, the formula from dev_tuning.csv.
Once the git tag selection-locked exists, a different list is never written.
"""
import argparse
import csv
import hashlib
import io
import json
import random
import subprocess
from pathlib import Path

from score import FORMULAS, PREDS_HELPER, PREDS_M0, TUNING, load_ids, load_preds, rank_images

SUBMISSION = Path("submission.json")
LOCKED = Path("artifacts/selection_locked.csv")
TAG = "selection-locked"


def chosen_formula():
    with open(TUNING, encoding="utf-8", newline="") as f:
        chosen = [r["formula"] for r in csv.DictReader(f) if r["chosen"] == "true"]
    if len(chosen) != 1 or chosen[0] not in FORMULAS:
        raise SystemExit(f"Expected exactly one chosen formula in {TUNING}, got {chosen}")
    return chosen[0]


def build(pool, k, seed, formula, m0, helper):
    """Return [(method, rank, sample_id, score)]; baseline has no score."""
    pool = sorted(pool)
    if not 0 < k <= len(pool) or len(set(pool)) != len(pool):
        raise SystemExit(f"Invalid k={k} for a pool of {len(pool)} images")
    baseline = random.Random(seed).sample(pool, k)
    proposed = rank_images(pool, formula, m0, helper)[:k]
    return ([("baseline", i, s, "") for i, s in enumerate(baseline, 1)]
            + [("proposed", i, s, f"{v:.6f}") for i, (s, v) in enumerate(proposed, 1)])


def to_bytes(rows):
    text = io.StringIO(newline="")
    w = csv.writer(text, lineterminator="\n")
    w.writerow(["method", "rank", "sample_id", "score"])
    w.writerows(rows)
    return text.getvalue().encode("utf-8")


def is_tagged():
    cmd = ["git", "rev-parse", "-q", "--verify", f"refs/tags/{TAG}"]
    return subprocess.run(cmd, capture_output=True).returncode == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="compare with the existing file, write nothing")
    ap.add_argument("--out", type=Path, default=LOCKED)
    args = ap.parse_args()

    protocol = json.loads(SUBMISSION.read_text(encoding="utf-8"))["protocol"]
    k, seed, formula = protocol["k"], protocol["baseline"]["seed"], chosen_formula()
    rows = build(load_ids("pool"), k, seed, formula, load_preds(PREDS_M0), load_preds(PREDS_HELPER))
    data = to_bytes(rows)
    # newline-normalised, so the comparison does not depend on git autocrlf
    current = args.out.read_bytes().replace(b"\r\n", b"\n") if args.out.exists() else None

    by_method = {m: {r[2] for r in rows if r[0] == m} for m in ("baseline", "proposed")}
    zero = sum(r[0] == "proposed" and float(r[3]) == 0 for r in rows)
    print(f"k={k} seed={seed} formula={formula}")
    print(f"In both lists: {len(by_method['baseline'] & by_method['proposed'])}; "
          f"proposed with zero score: {zero}")
    print(f"sha256: {hashlib.sha256(data).hexdigest()}")

    if args.check:
        if current != data:
            raise SystemExit(f"MISMATCH with {args.out}" if current is not None else f"{args.out} not found")
        print(f"MATCH with {args.out}")
        return
    if args.out == LOCKED and current not in (None, data) and is_tagged():
        raise SystemExit(f"{LOCKED} is locked by tag {TAG} and would change; nothing written")
    args.out.write_bytes(data)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
