"""Deterministic greedy person matching shared by dev tuning and verification.

GT uses COCO dictionaries (category_id=1, bbox=[x,y,w,h], iscrowd).
Predictions are person-only CSV dictionaries (conf,x1,y1,x2,y2), in original
image pixels. No label files are opened by this module. Matches are computed
against ALL non-crowd persons before filtering unmatched GT by height.
"""
import csv
import math


def _box(values):
    values = tuple(float(v) for v in values)
    if len(values) != 4 or not all(math.isfinite(v) for v in values):
        raise ValueError("A box must contain four finite numbers")
    if values[2] < values[0] or values[3] < values[1]:
        raise ValueError("Inverted box coordinates")
    return values


def coco_to_xyxy(bbox):
    x, y, width, height = (float(v) for v in bbox)
    if width < 0 or height < 0:
        raise ValueError("Negative COCO box dimensions")
    return _box((x, y, x + width, y + height))


def iou(left, right):
    """Continuous-coordinate IoU; zero-area boxes have IoU zero (no +1)."""
    a, b = _box(left), _box(right)
    intersection = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0.0, min(a[3], b[3]) - max(a[1], b[1]))
    union = ((a[2] - a[0]) * (a[3] - a[1])
             + (b[2] - b[0]) * (b[3] - b[1]) - intersection)
    return intersection / union if union > 0 else 0.0


def prediction_box(prediction):
    return _box(prediction[key] for key in ("x1", "y1", "x2", "y2"))


def load_predictions(prediction_path, split_path="artifacts/split.csv"):
    """Return every dev/pool sample, including [] for images without boxes.

    CSVs contain only person predictions. Values are parsed here so callers do
    not compare strings or accidentally restrict evaluation to images with rows.
    """
    with open(split_path, encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    ids = [r["sample_id"] for r in rows if r["role"] in ("dev", "pool")]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate sample_id in split")
    result = {sid: [] for sid in sorted(ids)}
    with open(prediction_path, encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["sample_id", "conf", "x1", "y1", "x2", "y2"]:
            raise ValueError("Unexpected prediction CSV header")
        for row in reader:
            sid = row["sample_id"]
            if sid not in result:
                raise ValueError(f"Prediction outside dev/pool: {sid}")
            pred = {key: float(row[key]) for key in ("conf", "x1", "y1", "x2", "y2")}
            if not math.isfinite(pred["conf"]) or not 0 <= pred["conf"] <= 1:
                raise ValueError("Invalid prediction confidence")
            prediction_box(pred)
            result[sid].append(pred)
    return result


def match_persons(ground_truth, predictions, conf_threshold=0.30, iou_threshold=0.50):
    """Return (original GT index, original prediction index, IoU) tuples.

    Greedy by descending confidence, then box coordinates, then input index.
    Pick the highest-IoU unmatched person; ties use COCO annotation id, box,
    then original index. This is the lab protocol, not COCO AP evaluation.
    """
    if not 0 <= conf_threshold <= 1 or not 0 < iou_threshold <= 1:
        raise ValueError("Invalid matching thresholds")
    candidates = [(index, coco_to_xyxy(gt["bbox"]))
                  for index, gt in enumerate(ground_truth)
                  if gt["category_id"] == 1 and gt.get("iscrowd", 0) == 0]
    ordered = []
    for index, pred in enumerate(predictions):
        confidence = float(pred["conf"])
        if not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise ValueError("Invalid prediction confidence")
        box = prediction_box(pred)
        if confidence >= conf_threshold:
            ordered.append((index, confidence, box))
    ordered.sort(key=lambda item: (-item[1], item[2], item[0]))
    matched, used = [], set()
    for pred_index, _, pred_box in ordered:
        choices = [(gt_index, gt_box, iou(pred_box, gt_box))
                   for gt_index, gt_box in candidates if gt_index not in used]
        if not choices:
            break
        best_index, _, overlap = min(choices, key=lambda item: (
            -item[2], ground_truth[item[0]].get("id", item[0]), item[1], item[0]))
        if overlap >= iou_threshold:
            used.add(best_index)
            matched.append((best_index, pred_index, overlap))
    return matched


def missed_small_persons(ground_truth, predictions, conf_threshold=0.30,
                         iou_threshold=0.50, min_height=8, max_height=32):
    """Return original unmatched GT dictionaries with min_height <= h < max_height.

    Nonempty output is a GT-based candidate failure. Human confirmation is
    still required for verified=true after selection lock.
    """
    if not 0 <= min_height < max_height or not math.isfinite(max_height):
        raise ValueError("Invalid height range")
    matched = {gt_index for gt_index, _, _ in match_persons(
        ground_truth, predictions, conf_threshold, iou_threshold)}
    return [gt for index, gt in enumerate(ground_truth)
            if gt["category_id"] == 1 and gt.get("iscrowd", 0) == 0
            and min_height <= float(gt["bbox"][3]) < max_height and index not in matched]
