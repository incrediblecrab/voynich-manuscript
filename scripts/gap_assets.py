"""Pin the public runtime images and word records used for the spacing pilot; verify offline by default."""

import argparse
import csv
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

from PIL import Image

from build_indexes import DATA, OUT, ROOT

STUDY = DATA / "gap-study"
ASSETS = STUDY / "assets.csv"
SNAPSHOT = "956a7c4fc39981f4d116fa3f4edfccce6d065571"
UPSTREAM = "data/voynich-units/morphometry_voynichese/voynichese_boxes"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def fetch(url):
    with urlopen(url, timeout=30) as reply:
        raw = reply.read(4_000_001)
    if len(raw) > 4_000_000:
        raise ValueError(f"oversized asset: {url}")
    return raw


def expected(page):
    return (("boxes", f"{page}.js", f"https://raw.githubusercontent.com/lrozanova/voynich-units/{SNAPSHOT}/{UPSTREAM}/{page}.js"), ("views", f"{page}.jpg", f"https://www.voynichese.com/2/data/folio/image/glance/color/large/{page}.jpg"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true", help="create initial manifest, never overwrite it")
    parser.add_argument("--box-dir", type=Path, help="use local files from the pinned upstream tree during snapshot")
    parser.add_argument("--restore", action="store_true", help="restore missing bytes from the manifest, verifying the hash")
    parser.add_argument('--atlas', action='store_true', help='operate on the disjoint rest-of-atlas manifest')
    options = parser.parse_args()
    manifest = STUDY / 'atlas-assets-extra.csv' if options.atlas else ASSETS
    if options.snapshot and (manifest.exists() or options.restore):
        parser.error("a snapshot must be new, not a restore or a replacement for existing hashes")
    if not options.snapshot:
        with manifest.open() as f:
            entries = list(csv.DictReader(f))
        for entry in entries:
            path = ROOT / entry['path']
            if not path.exists() and options.restore:
                raw = fetch(entry['url'])
                if digest(raw) != entry['sha256']:
                    raise ValueError(f"source changed: {path.name}")
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(raw)
            if digest(path.read_bytes()) != entry['sha256']:
                raise ValueError(f"hash mismatch: {path}")
        print(f"Verified {len(entries)} pinned assets")
        return
    with (OUT / "boundary-cases.csv").open() as f:
        pages = sorted({r["ivtff_page"] for r in csv.DictReader(f)})
    if options.atlas:
        if not options.box_dir:
            parser.error('initial atlas inventory requires the pinned checkout box directory')
        pages = sorted({p.stem for p in options.box_dir.glob('*.js')} - set(pages))
    for sub in ('boxes', 'views'):
        (STUDY / sub).mkdir(parents=True, exist_ok=True)

    def acquire(page):
        rows = []
        for kind, name, url in expected(page):
            path = STUDY / kind / name
            raw = (options.box_dir / name).read_bytes() if kind == 'boxes' and options.box_dir else fetch(url)
            if kind == 'views':
                with Image.open(io.BytesIO(raw)) as im:
                    if im.format != 'JPEG' or im.width < 100:
                        raise ValueError(f"unexpected image: {url}")
                    im.verify()
            elif len(json.loads(raw)) != 2:
                raise ValueError(f"unexpected word records: {url}")
            if path.exists() and path.read_bytes() != raw:
                raise ValueError(f"refusing to overwrite changed source: {path}")
            path.write_bytes(raw)
            rows.append((page, kind, path.relative_to(ROOT), digest(raw), len(raw), url))
        return rows

    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = [r for result in pool.map(acquire, pages) for r in result]
    with manifest.open('x', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(('page','kind','path','sha256','bytes','url')); w.writerows(rows)
    print(f"Pinned {len(rows)} files for {len(pages)} pages; {sum(r[4] for r in rows)} bytes")


if __name__ == '__main__':
    main()
