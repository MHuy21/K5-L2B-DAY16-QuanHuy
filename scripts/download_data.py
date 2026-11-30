"""Download only the part of COCO val2017 needed for the lab (about 178 MB).

Usage (from repo root): python scripts/download_data.py [--limit N]
Safe to re-run: existing files are kept, missing images are retried.
"""
import argparse
import io
import json
import random
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ZIP_URL = "http://images.cocodataset.org/annotations/annotations_trainval2017.zip"
IMG_URL = "http://images.cocodataset.org/val2017/{:012d}.jpg"
MEMBER = "annotations/instances_val2017.json"
ANN = Path("data") / MEMBER
IMG_DIR = Path("data/val2017")
SEED, N_DEV, N_POOL, N_RESERVE = 16, 200, 800, 50


class HttpFile(io.RawIOBase):
    """Read-only seekable file over HTTP Range, so zipfile fetches one member only."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        req = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(req, timeout=60) as r:
            self.size = int(r.headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off + (0, self.pos, self.size)[whence]
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size:
            return 0
        end = min(self.pos + len(buf), self.size) - 1
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            if r.status != 206:
                raise OSError("server ignored the Range request")
            data = r.read()
        buf[: len(data)] = data
        self.pos += len(data)
        return len(data)


def image_order(meta):
    """Shuffled ids: first N_DEV = dev, next N_POOL = pool, next N_RESERVE = reserve."""
    ids = sorted(im["id"] for im in meta["images"])
    random.Random(SEED).shuffle(ids)
    return ids[: N_DEV + N_POOL + N_RESERVE]


def fetch(img_id):
    path = IMG_DIR / f"{img_id:012d}.jpg"
    if path.exists():
        return True
    for attempt in range(4):
        try:
            with urllib.request.urlopen(IMG_URL.format(img_id), timeout=30) as r:
                data = r.read()
            tmp = path.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.replace(path)
            return True
        except OSError:
            time.sleep(1 + attempt)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only download the first N images (for testing)")
    args = ap.parse_args()
    ANN.parent.mkdir(parents=True, exist_ok=True)
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    if not ANN.exists():
        print("Downloading instances_val2017.json (7 MB compressed)...")
        with zipfile.ZipFile(io.BufferedReader(HttpFile(ZIP_URL), 1 << 20)) as z:
            ANN.write_bytes(z.read(MEMBER))
    ids = image_order(json.loads(ANN.read_bytes()))[: args.limit]
    print(f"Downloading {len(ids)} images...")
    with ThreadPoolExecutor(16) as ex:
        ok = sum(ex.map(fetch, ids))
    size = sum(p.stat().st_size for p in IMG_DIR.glob("*.jpg")) / 1e6
    print(f"Done: {ok}/{len(ids)} images, {size:.0f} MB")
    if ok < len(ids):
        raise SystemExit("Some images failed, run the script again.")


if __name__ == "__main__":
    main()
