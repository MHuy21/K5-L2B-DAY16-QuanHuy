"""Run the target (M0) and helper detectors on dev + pool images. Never reads labels.

Usage (from repo root, after scripts/prepare_data.py):
  python scripts/infer.py --limit 20 --out work/bench   # speed check
  python scripts/infer.py                               # full run
"""
import argparse
import csv
import hashlib
import json
import platform
import time
from datetime import datetime
from pathlib import Path

import torch
import torchvision
import ultralytics
from ultralytics import YOLO

IMG_DIR = Path("data/val2017")
CONF_MIN, NMS_IOU, MAX_DET = 0.05, 0.7, 300
MODELS = {
    "m0": {"weights": "yolo26n.pt", "imgsz": 640},
    "helper": {"weights": "yolo26s.pt", "imgsz": 1280},
}
WEIGHTS_SHA256 = {
    "yolo26n.pt": "9b09cc8bf347f0fc8a5f7657480587f25db09b34bf33b0652110fb03a8ad4fef",
    "yolo26s.pt": "646f8bc3fe0a656803d95c294f7852321748cb29d13466a1af8862e2db384a1b",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_samples(split_path):
    """Return sorted (sample_id, role) of dev and pool images; other roles are skipped."""
    with open(split_path, encoding="utf-8", newline="") as f:
        rows = [(r["sample_id"], r["role"]) for r in csv.DictReader(f)]
    rows = sorted(r for r in rows if r[1] in ("dev", "pool"))
    if len({s for s, _ in rows}) != len(rows):
        raise SystemExit("Duplicate sample_id in split file")
    return rows


def image_path(sample_id):
    return IMG_DIR / f"{sample_id.removeprefix('coco-')}.jpg"


def run_model(weights, imgsz, samples):
    model = YOLO(str(weights))
    kwargs = dict(imgsz=imgsz, conf=CONF_MIN, iou=NMS_IOU, max_det=MAX_DET,
                  classes=[0], device="cpu", verbose=False)
    model.predict(str(image_path(samples[0][0])), **kwargs)  # warm-up, not timed
    rows, start = [], time.perf_counter()
    for i, (sample_id, _) in enumerate(samples, 1):
        boxes = model.predict(str(image_path(sample_id)), **kwargs)[0].boxes
        found = [(round(c, 6), *(round(v, 2) for v in xyxy))
                 for c, xyxy in zip(boxes.conf.tolist(), boxes.xyxy.tolist())]
        rows += [(sample_id, *r) for r in sorted(found, key=lambda r: (-r[0], r[1:]))]
        if i % 100 == 0:
            print(f"  {i}/{len(samples)}", flush=True)
    return rows, time.perf_counter() - start


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", type=Path, default=Path("artifacts/split.csv"))
    ap.add_argument("--weights-dir", type=Path, default=Path("work"))
    ap.add_argument("--out", type=Path, default=Path("artifacts"))
    ap.add_argument("--limit", type=int, help="only the first N images (speed check)")
    args = ap.parse_args()

    samples = load_samples(args.split)[: args.limit]
    if not samples:
        raise SystemExit("No dev/pool images in split file")
    missing = [s for s, _ in samples if not image_path(s).exists()]
    if missing:
        raise SystemExit(f"{len(missing)} images missing, e.g. {missing[0]}")
    for name, expected in WEIGHTS_SHA256.items():
        if sha256((args.weights_dir / name).read_bytes()) != expected:
            raise SystemExit(f"Unexpected sha256 for {name}")

    args.out.mkdir(parents=True, exist_ok=True)
    meta = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "ultralytics": ultralytics.__version__,
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "device": "cpu",
        "class": "person",
        "conf_min_saved": CONF_MIN,
        "nms_iou": NMS_IOU,
        "max_det": MAX_DET,
        # newline-normalised, so the hash does not depend on git autocrlf
        "split_sha256": sha256(args.split.read_bytes().replace(b"\r\n", b"\n")),
        "images": {"total": len(samples),
                   **{r: sum(x == r for _, x in samples) for r in ("dev", "pool")}},
        "models": {},
    }
    for tag, cfg in MODELS.items():
        print(f"{tag}: {cfg['weights']} @{cfg['imgsz']}", flush=True)
        rows, sec = run_model(args.weights_dir / cfg["weights"], cfg["imgsz"], samples)
        with open(args.out / f"preds_{tag}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["sample_id", "conf", "x1", "y1", "x2", "y2"])
            w.writerows(rows)
        meta["models"][tag] = {
            **cfg, "sha256": WEIGHTS_SHA256[cfg["weights"]], "boxes": len(rows),
            "images_without_boxes": len(samples) - len({r[0] for r in rows}),
            "seconds": round(sec, 1), "sec_per_image": round(sec / len(samples), 3),
        }
        print(f"  {len(rows)} boxes, {sec / len(samples):.3f} s/image", flush=True)
    (args.out / "inference_meta.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
