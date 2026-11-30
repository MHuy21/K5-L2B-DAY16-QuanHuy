"""Prepare reproducible splits without inspecting pool labels.

Run from repo root: python scripts/prepare_data.py
Only this preparation step reads the original COCO annotations before selection
lock. It partitions them mechanically; it never prints label contents or counts.
Do not open work/pool_gt.json until the selection-locked tag exists.
"""
import csv
import io
import json
from pathlib import Path

import cv2
import numpy as np

from download_data import ANN, IMG_DIR, N_DEV, N_POOL, N_RESERVE, image_order

HAMMING_MAX = 6
SPLIT = Path("artifacts/split.csv")
WORK = Path("work")


def sample_id(image_id):
    return f"coco-{image_id:012d}"


def phash(image):
    """64 bits: grayscale -> 32x32 INTER_AREA -> DCT top-left 8x8.

    Compare all 64 coefficients (including DC) with their median, using strict
    greater-than. Flatten in row-major order. This convention is fixed here.
    """
    small = cv2.resize(image, (32, 32), interpolation=cv2.INTER_AREA)
    coefficients = cv2.dct(small.astype(np.float32))[:8, :8].reshape(-1)
    value = 0
    for bit in coefficients > np.median(coefficients):
        value = (value << 1) | int(bit)
    return value


def duplicate_groups(hashes):
    """Connected components of pHash pairs with Hamming distance <= 6.

    Components, including transitive links, must not cross dev/pool boundaries.
    Number groups by smallest image id, independent of dictionary order.
    """
    ids = sorted(hashes)
    parent = {image_id: image_id for image_id in ids}

    def root(image_id):
        while parent[image_id] != image_id:
            parent[image_id] = parent[parent[image_id]]
            image_id = parent[image_id]
        return image_id

    for index, left in enumerate(ids):
        for right in ids[index + 1:]:
            if (hashes[left] ^ hashes[right]).bit_count() <= HAMMING_MAX:
                a, b = root(left), root(right)
                parent[max(a, b)] = min(a, b)

    components = {}
    for image_id in ids:
        components.setdefault(root(image_id), []).append(image_id)
    groups = {image_id: "unknown" for image_id in ids}
    duplicates = [members for members in components.values() if len(members) > 1]
    for index, members in enumerate(sorted(duplicates, key=min), 1):
        for image_id in members:
            groups[image_id] = f"dup-{index:03d}"
    return groups, len(duplicates)


def assign_roles(order, groups):
    if len(order) != N_DEV + N_POOL + N_RESERVE or len(set(order)) != len(order):
        raise ValueError("Expected 1050 distinct candidate image ids")
    dev_ids = set(order[:N_DEV])
    dev_groups = {groups[i] for i in dev_ids if groups[i] != "unknown"}
    eligible = [i for i in order[N_DEV:]
                if groups[i] == "unknown" or groups[i] not in dev_groups]
    if len(eligible) < N_POOL:
        raise ValueError("Reserve exhausted: cannot form 800 independent pool images")
    pool_ids = set(eligible[:N_POOL])
    return {i: "dev" if i in dev_ids else "pool" if i in pool_ids else "excluded"
            for i in order}


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)
            + "\n").encode("utf-8")


def prepare():
    meta = json.loads(ANN.read_bytes())
    images = {im["id"]: im for im in meta["images"]}
    if len(images) != len(meta["images"]):
        raise ValueError("Duplicate image ids in COCO metadata")
    order = image_order(meta)
    hashes = {}
    for image_id in order:
        path = IMG_DIR / f"{image_id:012d}.jpg"
        if not path.is_file():
            raise ValueError(f"Missing image: {path}; re-run download_data.py")
        # Decode in color first so the grayscale conversion is explicit.
        image = cv2.imdecode(np.frombuffer(path.read_bytes(), dtype=np.uint8),
                             cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Unreadable image: {path}")
        if image.shape[:2] != (images[image_id]["height"], images[image_id]["width"]):
            raise ValueError(f"Image dimensions disagree with metadata: {path}")
        hashes[image_id] = phash(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))

    groups, cluster_count = duplicate_groups(hashes)
    roles = assign_roles(order, groups)
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(["sample_id", "role", "group_id"])
    # Preserve the original shuffled order, including excluded candidates.
    writer.writerows((sample_id(i), roles[i], groups[i]) for i in order)
    outputs = {SPLIT: text.getvalue().encode("utf-8")}

    # No labels are consulted to select images. Partition annotations only after
    # the split is fixed; preserve every category for downstream COCO matching.
    common = {key: meta[key] for key in ("info", "licenses", "categories") if key in meta}
    for role in ("dev", "pool"):
        role_ids = {i for i in order if roles[i] == role}
        subset = {**common,
                  "images": [images[i] for i in order if i in role_ids],
                  "annotations": [ann for ann in meta["annotations"]
                                  if ann["image_id"] in role_ids]}
        outputs[WORK / f"{role}_gt.json"] = json_bytes(subset)

    # Explicit whitelist prevents annotations from leaking into public metadata.
    image_keys = ("id", "file_name", "width", "height", "license", "coco_url",
                  "flickr_url", "date_captured")
    image_meta = {"images": [{key: images[i][key] for key in image_keys if key in images[i]}
                              for i in order],
                  "licenses": meta.get("licenses", [])}
    outputs[WORK / "image_meta.json"] = json_bytes(image_meta)

    # Serialize everything before publishing outputs; split.csv is written last
    # so inference sees the split only once its supporting files are ready.
    for path in [p for p in outputs if p != SPLIT] + [SPLIT]:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_bytes(outputs[path])
        temporary.replace(path)

    replaced = sum(roles[i] == "excluded" for i in order[N_DEV:N_DEV + N_POOL])
    print(f"Validated images: {len(order)}")
    print(f"Split: dev={N_DEV}, pool={N_POOL}, excluded={len(order) - N_DEV - N_POOL}")
    print(f"Near-duplicate clusters: {cluster_count}; reserve images used: {replaced}")
    print("Wrote artifacts/split.csv and work/{dev_gt,pool_gt,image_meta}.json")
    print("Pool labels remain sealed: do not open pool_gt.json before selection-locked.")


if __name__ == "__main__":
    try:
        prepare()
    except (OSError, ValueError, KeyError) as error:
        # Avoid printing source JSON (which contains pool labels) on failure.
        if isinstance(error, json.JSONDecodeError):
            raise SystemExit("Invalid COCO JSON; re-download annotations") from None
        raise SystemExit(str(error)) from None
