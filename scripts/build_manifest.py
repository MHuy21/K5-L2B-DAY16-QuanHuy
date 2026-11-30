"""Prepare a per-image manifest after selection lock, without reading labels.

Usage in GD5 (use the actual download date):
  python scripts/build_manifest.py --access-date YYYY-MM-DD

Default output is work/manifest_preview.csv. Rights remain review/excluded until
the reviewer supplies --rights-csv with columns sample_id,rights_status,
approved_use,rights_checked_on,rights_checked_by,share_allowed. This script
copies reviewed decisions; it does not perform a legal or Flickr license review.
Use --out data_manifest.csv when ready for C08. Never replace locked selections
because an image needs rights review.
"""
import argparse
import csv
import hashlib
import io
import json
from datetime import date
from pathlib import Path

FIELDS = ["sample_id", "source_name", "source_url", "source_version",
          "source_item_id", "access_date", "license_ref", "rights_status",
          "approved_use", "rights_checked_on", "rights_checked_by",
          "share_allowed", "transformations", "checksum", "role", "group_id"]
REVIEW_FIELDS = ["rights_status", "approved_use", "rights_checked_on",
                 "rights_checked_by", "share_allowed"]


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def unique_index(rows, key):
    result = {}
    for row in rows:
        if row[key] in result:
            raise ValueError(f"Duplicate {key}: {row[key]}")
        result[row[key]] = row
    return result


def build_rows(selection, split, metadata, image_dir, access_date, reviews=()):
    date.fromisoformat(access_date)
    split_index = unique_index(split, "sample_id")
    image_index = unique_index(metadata["images"], "id")
    license_index = unique_index(metadata["licenses"], "id")
    review_index = unique_index(reviews, "sample_id")
    selected_ids = set()
    per_method = set()
    for selected in selection:
        sid, method = selected["sample_id"], selected["method"]
        if method not in ("baseline", "proposed"):
            raise ValueError("Unexpected selection method")
        if (method, sid) in per_method:
            raise ValueError(f"Duplicate selection within {method}: {sid}")
        per_method.add((method, sid))
        if sid not in split_index or split_index[sid]["role"] != "pool":
            raise ValueError(f"Selected sample is not in pool: {sid}")
        selected_ids.add(sid)
    if not selected_ids:
        raise ValueError("Selection list is empty")
    if set(review_index) - selected_ids:
        raise ValueError("Rights review contains samples outside locked selection")
    rows = []
    for sid in sorted(selected_ids):
        if not sid.startswith("coco-") or len(sid) != 17 or not sid[5:].isdigit():
            raise ValueError(f"Invalid sample id: {sid}")
        image_id = int(sid[5:])
        image = image_index[image_id]
        license_info = license_index.get(image.get("license"), {})
        license_ref = " | ".join(str(license_info[k]) for k in ("name", "url")
                                 if license_info.get(k))
        rights = dict(rights_status="review", approved_use="lab",
                      rights_checked_on="", rights_checked_by="", share_allowed="review")
        if sid in review_index:
            rights = {key: review_index[sid][key] for key in REVIEW_FIELDS}
            if rights["rights_status"] not in ("allowed", "review", "blocked"):
                raise ValueError(f"Invalid rights_status: {sid}")
            if rights["share_allowed"] not in ("yes", "no", "review"):
                raise ValueError(f"Invalid share_allowed: {sid}")
            date.fromisoformat(rights["rights_checked_on"])
            if not rights["rights_checked_by"].strip() or not rights["approved_use"].strip():
                raise ValueError(f"Incomplete rights review: {sid}")
            if rights["rights_status"] == "allowed" and not (license_ref and image.get("coco_url")):
                raise ValueError(f"Missing source/license for allowed sample: {sid}")
            # Sharing filter prescribed by the lab plan; final source review is
            # still the reviewer's responsibility, not inferred from metadata.
            if rights["share_allowed"] == "yes" and (
                    image.get("license") not in (4, 5, 7, 8)
                    or rights["rights_status"] != "allowed"):
                raise ValueError(f"Sharing decision conflicts with lab policy: {sid}")
        path = Path(image_dir) / f"{image_id:012d}.jpg"
        rows.append(dict(sample_id=sid, source_name="COCO",
                         source_url=image.get("coco_url", ""), source_version="val2017",
                         source_item_id=str(image_id), access_date=access_date,
                         license_ref=license_ref, **rights, transformations="none",
                         checksum=hashlib.sha256(path.read_bytes()).hexdigest(),
                         role="pool" if rights["rights_status"] == "allowed" else "excluded",
                         group_id=split_index[sid]["group_id"]))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", type=Path, default=Path("artifacts/selection_locked.csv"))
    parser.add_argument("--split", type=Path, default=Path("artifacts/split.csv"))
    parser.add_argument("--metadata", type=Path, default=Path("work/image_meta.json"))
    parser.add_argument("--image-dir", type=Path, default=Path("data/val2017"))
    parser.add_argument("--access-date", required=True, help="Actual image download date YYYY-MM-DD")
    parser.add_argument("--rights-csv", type=Path, help="Per-image decisions supplied by reviewer")
    parser.add_argument("--out", type=Path, default=Path("work/manifest_preview.csv"))
    args = parser.parse_args()
    rows = build_rows(read_rows(args.selection), read_rows(args.split),
                      json.loads(args.metadata.read_bytes()), args.image_dir,
                      args.access_date, read_rows(args.rights_csv) if args.rights_csv else ())
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.out.with_suffix(args.out.suffix + ".tmp")
    temporary.write_bytes(stream.getvalue().encode("utf-8"))
    temporary.replace(args.out)
    pending = sum(r["rights_status"] != "allowed" for r in rows)
    print(f"Wrote {len(rows)} unique samples to {args.out}; {pending} not allowed/pending.")
    if pending:
        print("Do not replace selections. Resolve rights and document exclusions in GD5.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(str(error)) from None
