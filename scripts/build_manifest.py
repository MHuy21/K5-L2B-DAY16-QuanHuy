"""Prepare a per-image manifest after selection lock, without reading labels.

Usage in GD5 (use the actual download date):
  python scripts/build_manifest.py --access-date YYYY-MM-DD

Default output is work/manifest_preview.csv. Supply --rights-csv with columns
sample_id,rights_status,approved_use,rights_checked_on,rights_checked_by,
share_allowed for recorded per-image decisions. Alternatively use
--review-coco-metadata --checked-on YYYY-MM-DD --checked-by IDENTITY to apply
the lab policy to known recorded licenses. Without either, rights stay review.
This script does not perform a legal or live Flickr license review.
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
LICENSE_URLS = {1: "creativecommons.org/licenses/by-nc-sa/2.0",
                2: "creativecommons.org/licenses/by-nc/2.0",
                3: "creativecommons.org/licenses/by-nc-nd/2.0",
                4: "creativecommons.org/licenses/by/2.0",
                5: "creativecommons.org/licenses/by-sa/2.0",
                6: "creativecommons.org/licenses/by-nd/2.0",
                7: "flickr.com/commons/usage",
                8: "www.usa.gov/copyright.shtml"}


def metadata_reviews(selection, metadata, checked_on, checked_by):
    """Apply the lab's local noncommercial-use policy to COCO license metadata.

    This is an automated metadata check, not a live check of each Flickr page.
    Public figures still require source-page/license/author review in GD6.
    """
    date.fromisoformat(checked_on)
    if not checked_by.strip():
        raise ValueError("A truthful reviewer/automation identity is required")
    images = unique_index(metadata["images"], "id")
    licenses = unique_index(metadata["licenses"], "id")
    reviews = []
    for sid in sorted({r["sample_id"] for r in selection}):
        im = images[int(sid.removeprefix("coco-"))]
        license_id = im.get("license")
        info = licenses.get(license_id, {})
        url = info.get("url", "").removeprefix("https://").removeprefix("http://").rstrip("/")
        known = (license_id in LICENSE_URLS and url == LICENSE_URLS[license_id]
                 and bool(info.get("name")) and bool(im.get("coco_url")))
        reviews.append(dict(sample_id=sid, rights_status="allowed" if known else "review",
                            approved_use="lab", rights_checked_on=checked_on,
                            rights_checked_by=checked_by,
                            share_allowed=("yes" if license_id in (4, 5, 7, 8) else "no")
                            if known else "review"))
    return reviews


def write_csv(path, fields, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(stream.getvalue().encode("utf-8"))
    temporary.replace(path)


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
    parser.add_argument("--review-coco-metadata", action="store_true",
                        help="Apply the lab policy to recorded COCO licenses (not live Flickr review)")
    parser.add_argument("--checked-on", help="Metadata review date YYYY-MM-DD")
    parser.add_argument("--checked-by", help="Actual reviewer or automation identity")
    parser.add_argument("--rights-out", type=Path, default=Path("artifacts/rights_review.csv"))
    parser.add_argument("--out", type=Path, default=Path("work/manifest_preview.csv"))
    args = parser.parse_args()
    selection = read_rows(args.selection)
    metadata = json.loads(args.metadata.read_bytes())
    if args.review_coco_metadata:
        if args.rights_csv or not args.checked_on or not args.checked_by:
            parser.error("Metadata review requires --checked-on, --checked-by and no --rights-csv")
        reviews = metadata_reviews(selection, metadata, args.checked_on, args.checked_by)
    else:
        reviews = read_rows(args.rights_csv) if args.rights_csv else ()
    rows = build_rows(selection, read_rows(args.split), metadata, args.image_dir,
                      args.access_date, reviews)
    if args.review_coco_metadata:
        write_csv(args.rights_out, ["sample_id"] + REVIEW_FIELDS, reviews)
    write_csv(args.out, FIELDS, rows)
    pending = sum(r["rights_status"] != "allowed" for r in rows)
    print(f"Wrote {len(rows)} unique samples to {args.out}; {pending} not allowed/pending.")
    if pending:
        print("Do not replace selections. Resolve rights and document exclusions in GD5.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(str(error)) from None
