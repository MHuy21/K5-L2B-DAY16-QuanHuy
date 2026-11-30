"""Validate the submission files before handing in.

Usage (from repo root): python scripts/check_submission.py
Exit code 0 when every check passes, 1 otherwise.
"""
import csv
import io
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

SELECTED_COLS = ["method", "rank", "sample_id", "verified", "reference"]
MANIFEST_COLS = [
    "sample_id", "source_name", "source_url", "source_version", "source_item_id",
    "access_date", "license_ref", "rights_status", "approved_use", "rights_checked_on",
    "rights_checked_by", "share_allowed", "transformations", "checksum", "role", "group_id"]
TOP_KEYS = ["schema", "group_id", "track", "status", "protocol"]
PROTOCOL_KEYS = ["pool", "evaluation_unit", "baseline", "proposed", "split_rule",
                 "verification_rule", "k", "target_failure"]
REPORT_SECTIONS = ["Vấn đề và nghiên cứu", "Dữ liệu và quyền sử dụng", "Cài đặt và chạy lại",
                   "Đối chứng và kết quả", "Phân tích lỗi và bước tiếp theo", "Demo và đóng góp"]
LOCKED = "artifacts/selection_locked.csv"
TAG = "selection-locked"
failed = 0


def check(ok, message, detail=""):
    global failed
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {message}" + (f" -> {detail}" if not ok and detail else ""))
    return ok


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")


def read_text(path):
    """UTF-8 text without BOM, or None (reported as a failure)."""
    try:
        raw = Path(path).read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        check(False, f"{path} readable as UTF-8", e)
        return None
    check(not raw.startswith(b"\xef\xbb\xbf"), f"{path} is UTF-8 without BOM")
    return text


def read_csv(path, columns):
    text = read_text(path)
    if text is None:
        return []
    reader = csv.DictReader(io.StringIO(text, newline=""))
    check(reader.fieldnames == columns, f"{path} header unchanged", reader.fieldnames)
    rows = list(reader)
    check(bool(rows), f"{path} has data rows")
    return rows


def is_iso_date(value):
    try:
        return bool(date.fromisoformat(value or ""))
    except ValueError:
        return False


def check_json():
    text = read_text("submission.json")
    try:
        sub = json.loads(text or "")
    except json.JSONDecodeError as e:
        check(False, "submission.json is valid JSON", e)
        return None
    protocol = sub.get("protocol", {})
    check(list(sub) == TOP_KEYS and list(protocol) == PROTOCOL_KEYS, "submission.json keys unchanged")
    check(sub.get("schema") == "day16-codex-v1" and sub.get("track") == "A", "schema and track unchanged")
    check(bool(sub.get("group_id")), "group_id filled")
    check(sub.get("status") in ("completed", "partial"), "status is completed or partial", sub.get("status"))
    blank = [k for k, v in protocol.items() if v in ("", None)]
    check(not blank, "protocol fields filled", blank)
    k = protocol.get("k")
    k_ok = check(type(k) is int and k > 0, "protocol.k is a positive integer", k)
    seeds = {m: protocol.get(m, {}).get("seed") for m in ("baseline", "proposed")}
    check(type(seeds["baseline"]) is int, "baseline seed is an integer", seeds["baseline"])
    check(seeds["proposed"] is None or type(seeds["proposed"]) is int, "proposed seed is null or an integer")
    check(all(protocol.get(m, {}).get("name") for m in seeds), "method names filled")
    return k if k_ok else None


def check_selected(k):
    rows = read_csv("evidence/selected.csv", SELECTED_COLS)
    check({r["method"] for r in rows} == {"baseline", "proposed"}, "both methods present, no others")
    check(all(r["verified"] in ("true", "false") for r in rows), "verified is true or false")
    missing = sorted({r["reference"] for r in rows
                      if not r["reference"] or not Path(r["reference"].split("#")[0]).is_file()})
    check(not missing, "every reference points to an existing file", missing[:3])
    for method in ("baseline", "proposed"):
        part = [r for r in rows if r["method"] == method]
        check(k is not None and [r["rank"] for r in part] == [str(i) for i in range(1, k + 1)],
              f"{method}: ranks are 1..{k} in order", f"{len(part)} rows")
        check(len({r["sample_id"] for r in part}) == len(part), f"{method}: no repeated sample")
        hits = sum(r["verified"] == "true" for r in part)
        if part:
            print(f"       {method}: {hits}/{len(part)} = {100 * hits / len(part):.1f}%  (compare with README)")
    return rows


def check_locked(rows):
    if not check(Path(LOCKED).is_file(), f"{LOCKED} exists"):
        return
    with open(LOCKED, encoding="utf-8", newline="") as f:
        locked = [(r["method"], r["rank"], r["sample_id"]) for r in csv.DictReader(f)]
    check(sorted(locked) == sorted((r["method"], r["rank"], r["sample_id"]) for r in rows),
          "selected.csv matches the locked list")
    tagged = check(git("rev-parse", "-q", "--verify", f"refs/tags/{TAG}").returncode == 0, f"git tag {TAG} exists")
    if tagged:
        check(git("merge-base", "--is-ancestor", TAG, "HEAD").returncode == 0, f"{TAG} is in the history of HEAD")
        check(git("diff", "--quiet", TAG, "--", LOCKED).returncode == 0, f"{LOCKED} unchanged since {TAG}")


def check_manifest(selected):
    rows = read_csv("data_manifest.csv", MANIFEST_COLS)
    by_id = {r["sample_id"]: r for r in rows}
    check(len(by_id) == len(rows), "manifest sample_id unique")
    used = {r["sample_id"] for r in selected}
    absent = sorted(used - set(by_id))
    check(not absent, "every selected sample is in the manifest", absent[:3])
    used_rows = [by_id[s] for s in used if s in by_id]
    check(all(r["role"] == "pool" for r in used_rows), "selected samples have role=pool")
    check(all(r["rights_status"] == "allowed" for r in used_rows), "selected samples have rights_status=allowed")
    check(all(r["rights_status"] in ("allowed", "review", "blocked") for r in rows), "rights_status values valid")
    check(all(r["share_allowed"] in ("yes", "no", "review") for r in rows), "share_allowed values valid")
    check(all(r["role"] in ("train", "dev", "pool", "test", "excluded") for r in rows), "role values valid")
    required = [c for c in MANIFEST_COLS if c != "checksum"]
    blank = sorted({c for r in rows for c in required if not (r[c] or "").strip()})
    check(not blank, "manifest fields filled", blank)
    check(all(is_iso_date(r[c]) for r in rows for c in ("access_date", "rights_checked_on")),
          "manifest dates are YYYY-MM-DD")
    with open("artifacts/split.csv", encoding="utf-8", newline="") as f:
        split = {r["sample_id"]: (r["role"], r["group_id"]) for r in csv.DictReader(f)}
    check(all(split.get(r["sample_id"]) == (r["role"], r["group_id"]) for r in rows),
          "manifest role and group_id agree with split.csv")


def check_readme():
    text = read_text("README.md") or ""
    lines = text.splitlines()
    absent = [s for s in REPORT_SECTIONS if f"### {s}" not in lines]
    check(not absent, "all report sections present", absent)
    left = [line[:50] for line in lines if re.fullmatch(r"\[[^\]]+\]", line.strip())]
    check(not left, "no template placeholder left in README", left[:3])
    images = re.findall(r"!\[[^\]]*\]\(([^)\s]+)", text)
    check(len(images) >= 3, "README shows at least 3 example images", len(images))
    local = [p for p in images if not p.startswith("http") and not Path(p).is_file()]
    check(not local, "README image files exist", local)


def check_tracked_files():
    tracked = git("ls-files").stdout.splitlines()
    bad = [p for p in tracked if p.startswith(("data/", "work/")) or p.endswith(".pt")]
    check(not bad, "no raw data, labels or weights tracked by git", bad[:3])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    k = check_json()
    selected = check_selected(k)
    check_locked(selected)
    check_manifest(selected)
    check_readme()
    check_tracked_files()
    print(f"\n{'ALL CHECKS PASSED' if not failed else f'{failed} CHECK(S) FAILED'}")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
