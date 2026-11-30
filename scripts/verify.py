"""Blind review preparation and merge (run from repo root).

  python scripts/verify.py sheet
  python scripts/verify.py merge

sheet checks the local selection-locked tag BEFORE opening pool labels, creates
artifacts/review_sheet.csv and work/review/index.html. Each reviewer exports a
CSV from the local page after reviewing independently. merge requires complete
reviews; disagreements/unsure need artifacts/review_resolution.csv with columns
sample_id,confirm,note. No automatic human confirmations are invented.
"""
import argparse
import csv
import hashlib
import io
import json
import random
import subprocess
from collections import defaultdict
from pathlib import Path

from matching import coco_to_xyxy, load_predictions, missed_small_persons, prediction_box

TAG = "selection-locked"
SELECTION = Path("artifacts/selection_locked.csv")
SHEET = Path("artifacts/review_sheet.csv")
REVIEW_DIR = Path("work/review")
REVIEW_FIELDS = ["review_id", "sample_id", "image_path", "confirm", "note"]
PROTECTED = ["artifacts/selection_locked.csv", "submission.json", "artifacts/split.csv",
             "artifacts/preds_m0.csv", "artifacts/preds_helper.csv",
             "artifacts/dev_tuning.csv", "scripts/score.py", "scripts/matching.py"]


def git(*args):
    result = subprocess.run(["git", *args], capture_output=True)
    if result.returncode:
        raise ValueError(f"Git check failed: {' '.join(args)}. Fetch the existing lock tag first.")
    return result.stdout


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def csv_bytes(fields, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def write_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def locked_content(name, data):
    """Comparable bytes; submission status may change after the lock, nothing else."""
    if name != "submission.json":
        return data.replace(b"\r\n", b"\n")
    content = json.loads(data)
    content.pop("status", None)
    return json.dumps(content, ensure_ascii=False).encode("utf-8")


def lock_check():
    commit = git("rev-parse", f"{TAG}^{{commit}}").decode().strip()
    git("merge-base", "--is-ancestor", commit, "HEAD")
    for name in PROTECTED:
        original = locked_content(name, git("show", f"{TAG}:{name}"))
        if locked_content(name, Path(name).read_bytes()) != original:
            raise ValueError(f"Locked input differs from {TAG}: {name}")
    return commit


def selected_samples():
    rows = read_csv(SELECTION)
    protocol = json.loads(Path("submission.json").read_bytes())["protocol"]
    pool = {r["sample_id"] for r in read_csv(Path("artifacts/split.csv")) if r["role"] == "pool"}
    k = protocol["k"]
    if len(rows) != 2 * k:
        raise ValueError("Locked selection must contain 2*K rows")
    for method in ("baseline", "proposed"):
        group = [r for r in rows if r["method"] == method]
        ids = [r["sample_id"] for r in group]
        if (len(group) != k or len(set(ids)) != k or not set(ids) <= pool
                or [int(r["rank"]) for r in group] != list(range(1, k + 1))):
            raise ValueError(f"Invalid locked selection: {method}")
    return rows


def blind_rows(selection, seed=16):
    ids = sorted({r["sample_id"] for r in selection})
    random.Random(seed).shuffle(ids)
    return [dict(review_id=f"review-{i:03d}", sample_id=sid,
                 image_path=f"work/review/review-{i:03d}.jpg", confirm="", note="")
            for i, sid in enumerate(ids, 1)]


def evaluate(ids):
    """Called only after lock_check. Evaluate selected samples, not pool-wide stats."""
    data = json.loads(Path("work/pool_gt.json").read_bytes())
    by_image = defaultdict(list)
    for annotation in data["annotations"]:
        sid = f"coco-{annotation['image_id']:012d}"
        if sid in ids:
            by_image[sid].append(annotation)
    available = {f"coco-{im['id']:012d}" for im in data["images"]}
    if not set(ids) <= available:
        raise ValueError("Selected images missing from pool GT")
    predictions = load_predictions("artifacts/preds_m0.csv")
    return {sid: dict(missed=missed_small_persons(by_image[sid], predictions[sid]),
                      predictions=[p for p in predictions[sid] if p["conf"] >= 0.30])
            for sid in ids}


HTML = r'''<!doctype html><html lang="vi"><meta charset="utf-8">
<title>Xem mù ảnh Lab16</title><style>
body{font:16px system-ui;margin:24px auto;max-width:1100px;padding:0 16px;background:#f4f6f8;color:#17202a}
button,select,input{font:inherit;padding:8px;margin:5px}header{position:sticky;top:0;background:#f4f6f8;padding:10px 0}
article{background:white;border-radius:12px;padding:18px;margin:20px 0}img{display:block;max-width:100%;height:auto;margin:12px auto}
textarea{width:95%;min-height:55px;font:inherit}label{white-space:nowrap}small{display:block;color:#566573}
</style><header><h1>Xem mù ảnh Lab16</h1>
<p>Đỏ: GT người nhỏ bị sót. Xanh: M0 conf ≥ 0,30. Có ít nhất một hộp đỏ là người thật chưa được M0 bắt đúng không?</p>
<label>Người xem <select id="who"><option value="quan">Quân</option><option value="huy">Huy</option></select></label>
<button id="download">Tải CSV phần mình</button><span id="progress"></span>
<small>10 ảnh đầu xem độc lập. Sau đó Huy xem dòng lẻ, Quân xem dòng chẵn. Không xem bảng lựa chọn hoặc kết quả người kia.
Đánh dấu unsure nếu không chắc. Phóng to bằng trình duyệt để xem người nhỏ. Lựa chọn được lưu trên trình duyệt này; hãy tải CSV để lưu bản chính.</small></header>
<main id="cards"></main><script>
const rows=__ROWS__, key='lab16-review-__HASH__';
let state={};try{state=JSON.parse(localStorage.getItem(key)||'{}')}catch(e){}
const who=document.querySelector('#who'),cards=document.querySelector('#cards');
function assigned(index){return index<10||(index+1)%2===(who.value==='huy'?1:0)}
function get(r){return state[who.value+':'+r.review_id]||{confirm:'',note:''}}
function progress(){let mine=rows.filter((r,i)=>assigned(i));document.querySelector('#progress').textContent=mine.filter(r=>get(r).confirm).length+'/'+mine.length+' ảnh đã trả lời'}
function save(r,c,n){state[who.value+':'+r.review_id]={confirm:c,note:n};try{localStorage.setItem(key,JSON.stringify(state))}catch(e){}progress()}
function render(){cards.replaceChildren();rows.forEach((r,index)=>{if(!assigned(index))return;
 const a=document.createElement('article'),h=document.createElement('h2');h.textContent=(index+1)+'. '+r.review_id+' · '+r.sample_id;a.append(h);
 const img=document.createElement('img');img.src=r.review_id+'.jpg';img.alt=r.review_id;img.loading='lazy';a.append(img);
 const note=document.createElement('textarea');note.placeholder='Ghi chú; nếu thấy người không có nhãn, ghi unlabeled_person';note.value=get(r).note;
 for(const value of ['yes','no','unsure']){let label=document.createElement('label'),input=document.createElement('input');input.type='radio';input.name=r.review_id;input.value=value;input.checked=get(r).confirm===value;input.onchange=()=>save(r,value,note.value);label.append(input,document.createTextNode(value));a.append(label)}
 note.oninput=()=>save(r,get(r).confirm,note.value);a.append(note);cards.append(a)});progress()}
function cell(v){return '"'+String(v).replaceAll('"','""')+'"'}
document.querySelector('#download').onclick=()=>{let header=['review_id','sample_id','image_path','confirm','note'];let lines=[header.join(',')];rows.forEach((r,i)=>{if(assigned(i)){let v={...r,...get(r)};lines.push(header.map(k=>cell(v[k])).join(','))}});let url=URL.createObjectURL(new Blob([lines.join('\n')+'\n'],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='review_'+who.value+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
who.onchange=render;render();</script></html>'''


def sheet():
    commit = lock_check()  # MUST run before evaluate opens pool_gt.json.
    selection = selected_samples()
    rows = blind_rows(selection)
    generated = csv_bytes(REVIEW_FIELDS, rows)
    if SHEET.exists() and SHEET.read_bytes().replace(b"\r\n", b"\n") != generated:
        raise ValueError("Existing review sheet differs or has answers. It will not be overwritten.")
    selected = {r["sample_id"] for r in rows}
    evidence = evaluate(selected)
    import cv2
    import numpy as np
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for row in rows:
        sid = row["sample_id"]
        source = Path("data/val2017") / f"{sid[5:]}.jpg"
        image = cv2.imdecode(np.frombuffer(source.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Unreadable image: {source}")
        boxes = [(prediction_box(p), (0, 180, 0)) for p in evidence[sid]["predictions"]]
        boxes += [(coco_to_xyxy(gt["bbox"]), (0, 0, 255)) for gt in evidence[sid]["missed"]]
        for box, color in boxes:
            x1, y1, x2, y2 = (int(round(v)) for v in box)
            cv2.rectangle(image, (x1, y1), (x2, y2), color, 1, cv2.LINE_8)
        # PNG would preserve colors best, but JPG is the plan's local review format.
        ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 98])
        if not ok:
            raise ValueError(f"Failed to encode review image: {sid}")
        write_bytes(Path(row["image_path"]), encoded.tobytes())
    selection_hash = digest(SELECTION.read_bytes().replace(b"\r\n", b"\n"))
    page = HTML.replace("__ROWS__", json.dumps(rows)).replace("__HASH__", selection_hash)
    write_bytes(REVIEW_DIR / "index.html", page.encode("utf-8"))
    # Detailed GT evidence is local, outside the blind sheet.
    write_bytes(Path("work/review_gt.json"), (json.dumps(evidence, sort_keys=True) + "\n").encode())
    metadata = dict(lock_tag=TAG, lock_commit=commit, selection_sha256=selection_hash,
                    review_sheet_sha256=digest(generated), shuffle_seed=16,
                    unique_images=len(rows), conf=0.30, iou=0.50, height_range=[8, 32],
                    height_upper_exclusive=True, shared_first_rows=10,
                    assignment="After row 10: Huy odd, Quan even (1-based)")
    write_bytes(Path("artifacts/review_meta.json"), (json.dumps(metadata, indent=2) + "\n").encode())
    write_bytes(SHEET, generated)
    print(f"Created {len(rows)} blind review rows and images; human answers remain blank.")
    print("Open work/review/index.html; each reviewer downloads their own CSV.")


def assigned_rows(rows, reviewer):
    parity = 1 if reviewer == "huy" else 0
    return [r for i, r in enumerate(rows, 1) if i <= 10 or i % 2 == parity]


def review_index(path, expected):
    rows = read_csv(path)
    index = {r["sample_id"]: r for r in rows}
    if len(index) != len(rows) or set(index) != {r["sample_id"] for r in expected}:
        raise ValueError(f"Missing/duplicate/unexpected review samples: {path}")
    for original in expected:
        row = index[original["sample_id"]]
        if any(row[k] != original[k] for k in ("review_id", "sample_id", "image_path")):
            raise ValueError(f"Review identity changed in {path}")
        if row["confirm"] not in ("yes", "no", "unsure"):
            raise ValueError(f"Unanswered/invalid review in {path}: {row['review_id']}")
    return index


def resolve_reviews(rows, huy, quan, resolutions):
    required = {r["sample_id"] for r in rows
                if any(index.get(r["sample_id"], {}).get("confirm") == "unsure" for index in (huy, quan))
                or (r["sample_id"] in huy and r["sample_id"] in quan
                    and huy[r["sample_id"]]["confirm"] != quan[r["sample_id"]]["confirm"])}
    resolution_index = {r["sample_id"]: r for r in resolutions}
    if len(resolution_index) != len(resolutions) or set(resolution_index) != required:
        raise ValueError("Resolution file must contain exactly all unsure/disagreement samples")
    resolved = {}
    for row in rows:
        sid = row["sample_id"]
        answers = [index[sid] for index in (huy, quan) if sid in index]
        if not answers:
            raise ValueError(f"Missing human review: {sid}")
        answer = resolution_index[sid] if sid in required else answers[0]
        if answer["confirm"] not in ("yes", "no", "unsure"):
            raise ValueError("Invalid resolution")
        if sid in required and not answer.get("note", "").strip():
            raise ValueError("Joint resolution requires a note")
        resolved[sid] = dict(confirm=answer["confirm"],
                             note=" | ".join(a.get("note", "") for a in answers if a.get("note"))
                             + (" | joint: " + answer["note"] if sid in required else ""))
    return resolved


def merge():
    lock_check()
    selection = selected_samples()
    rows = read_csv(SHEET)
    if rows != blind_rows(selection):
        raise ValueError("Review sheet differs from deterministic blank original")
    huy = review_index(Path("artifacts/review_huy.csv"), assigned_rows(rows, "huy"))
    quan = review_index(Path("artifacts/review_quan.csv"), assigned_rows(rows, "quan"))
    resolution_path = Path("artifacts/review_resolution.csv")
    resolved = resolve_reviews(rows, huy, quan, read_csv(resolution_path) if resolution_path.exists() else [])
    evidence = evaluate(set(resolved))
    manifest = read_csv(Path("data_manifest.csv"))
    rights = {r["sample_id"]: r for r in manifest}
    if len(rights) != len(manifest) or set(rights) != set(resolved):
        raise ValueError("Manifest must contain each selected sample exactly once")
    if any(r["rights_status"] != "allowed" or r["role"] != "pool" for r in manifest):
        raise ValueError("Unresolved rights: document exclusions and denominator policy before merging")
    verification = []
    verified = {}
    for row in rows:
        sid = row["sample_id"]
        misses = evidence[sid]["missed"]
        verified[sid] = bool(misses) and resolved[sid]["confirm"] == "yes"
        verification.append(dict(sample_id=sid, review_id=row["review_id"],
                                 gt_has_failure=str(bool(misses)).lower(),
                                 missed_count=len(misses),
                                 missed_gt_ids=";".join(str(a["id"]) for a in misses),
                                 confirm=resolved[sid]["confirm"],
                                 verified=str(verified[sid]).lower(), note=resolved[sid]["note"]))
    selected = [dict(method=r["method"], rank=r["rank"], sample_id=r["sample_id"],
                     verified=str(verified[r["sample_id"]]).lower(),
                     reference="artifacts/verification.csv") for r in selection]
    results = {}
    for method in ("baseline", "proposed"):
        group = [r for r in selected if r["method"] == method]
        hits = sum(r["verified"] == "true" for r in group)
        results[method] = dict(hits=hits, total=len(group), rate=hits / len(group))
    results["difference_percentage_points"] = 100 * (results["proposed"]["rate"] - results["baseline"]["rate"])
    results["overlap_images"] = len({r["sample_id"] for r in selection if r["method"] == "baseline"}
                                    & {r["sample_id"] for r in selection if r["method"] == "proposed"})
    results["shared_review_agreement"] = dict(agree=sum(huy[r["sample_id"]]["confirm"] == quan[r["sample_id"]]["confirm"] for r in rows[:10]), total=10)
    write_bytes(Path("artifacts/verification.csv"), csv_bytes(list(verification[0]), verification))
    write_bytes(Path("evidence/selected.csv"), csv_bytes(["method", "rank", "sample_id", "verified", "reference"], selected))
    write_bytes(Path("artifacts/results.json"), (json.dumps(results, indent=2) + "\n").encode())
    print("Merged complete human reviews into verification.csv, selected.csv and results.json.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("sheet", "merge"))
    args = parser.parse_args()
    {"sheet": sheet, "merge": merge}[args.command]()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(str(error)) from None
