"""Tests for scripts/minim_samples.py (population, geometry and raster extraction only)."""

import csv
import gzip
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import minim_samples as ms  # noqa: E402
from gap_register import local_support  # noqa: E402


# --------------------------------------------------------------------------- unit tests

def test_order_key_matches_hand_computed_digest():
    assert ms.order_key("f1r", 7) == "8d197bd771b2f409b99ad9bee4935858d6353204c976c1be860baea424526cde"
    assert ms.tile_id("f1r", 7) == "m-8d197bd771b2f409"


def test_exact_plain_matching():
    zl = {"a": ("f1r", "P", "qokal.daiin"), "b": ("f1r", "P", "daiin,okal"), "c": ("f1r", "L", "daiin"),
          "d": ("f1r", "P", "<%>dain.ol"), "e": ("f1r", "P", "dain.ol")}
    it = {"a": ("f1r", "P", "qokal.daiin"), "b": ("f1r", "P", "daiin.okal"), "c": ("f1r", "L", "daiin"),
          "d": ("f1r", "P", "dain.ol"), "e": ("f1r", "P", "daiin.ol"), "f": ("f1r", "P", "daiin")}
    assert ms.edition_problem("a", zl, it) == ""
    assert ms.edition_problem("b", zl, it) == "not_plain_payload"
    assert ms.edition_problem("c", zl, it) == "not_paragraph_locus"
    assert ms.edition_problem("d", zl, it) == ""  # paragraph tags only
    assert ms.edition_problem("e", zl, it) == "editions_disagree"
    assert ms.edition_problem("f", zl, it) == "locus_missing_in_ZL"
    assert ms.tokens_of("daiin,okal") == ["daiin,okal"]  # no loose matching inside marked tokens


def test_whole_token_runs_are_exact():
    texts = ["sar", "daiin", "ol", "sar", "daiin", "ol", "dain"]
    assert ms.whole_token_runs(["sar", "daiin", "ol"], texts) == [0, 3]
    assert ms.whole_token_runs(["ol", "dain"], texts) == [5]
    assert ms.whole_token_runs(["dai", "in"], texts) == []


def _expected_cell_centres(box, matrix):
    x, y, w, h = box
    a = np.asarray(matrix, float)
    jj, ii = np.meshgrid(np.arange(ms.TILE_W), np.arange(ms.TILE_H))
    u, v = x + (jj + 0.5) * w / ms.TILE_W, y + (ii + 0.5) * h / ms.TILE_H
    return a[0, 0] * u + a[0, 1] * v + a[0, 2], a[1, 0] * u + a[1, 1] * v + a[1, 2]


@pytest.mark.parametrize("matrix", [[[1, 0, 0], [0, 1, 0]], [[2, 0, 5], [0, 1, 3]]])
def test_remap_samples_output_cell_centres(matrix):
    # Linear ramps: bilinear sampling of x/y ramps returns the sample coordinate itself.
    yy, xx = np.indices((300, 400))
    box = (10.0, 20.0, 64.0, 32.0)
    ex, ey = _expected_cell_centres(box, matrix)
    tile_x = ms.extract_tile(np.uint8(np.minimum(xx, 255)), box, matrix)
    tile_y = ms.extract_tile(np.uint8(np.minimum(4 * yy, 255)), box, matrix)
    assert tile_x.shape == (32, 64) and tile_x.dtype == np.uint8
    # x ramp equals column index; centres sit at half pixels, so values round half to either side.
    assert np.all(np.abs(tile_x.astype(float) - ex) <= 0.5)
    assert np.allclose(tile_y.astype(float), 4 * ey)  # 4 * (k + 0.5) is an exact integer
    # Axis orientation: columns increase along x only, rows along y only.
    assert np.all(np.diff(tile_x.astype(int), axis=1) >= 0) and np.all(np.diff(tile_x.astype(int), axis=0) == 0)
    assert np.all(np.diff(tile_y.astype(int), axis=0) > 0) and np.all(np.diff(tile_y.astype(int), axis=1) == 0)


def test_remap_exact_on_even_ramp():
    yy, xx = np.indices((100, 120))
    photo = np.uint8(2 * xx)  # 2 * (k + 0.5) is exact
    tile = ms.extract_tile(photo, (10.0, 5.0, 64.0, 32.0), [[1, 0, 0], [0, 1, 0]])
    assert np.array_equal(tile[0], 2 * (10 + np.arange(64)) + 1)


def test_box_is_resampled_not_cropped_or_padded():
    # A 32 x 16 box is stretched onto 64 x 32: each viewer pixel becomes 2 x 2 cells.
    yy, xx = np.indices((100, 120))
    tile = ms.extract_tile(np.uint8(4 * xx), (20.0, 10.0, 32.0, 16.0), [[1, 0, 0], [0, 1, 0]])
    ex, _ = _expected_cell_centres((20.0, 10.0, 32.0, 16.0), [[1, 0, 0], [0, 1, 0]])
    assert np.allclose(tile.astype(float), 4 * ex)


def test_out_of_frame_is_rejected_not_clipped():
    ident = [[1, 0, 0], [0, 1, 0]]
    assert ms.geometry_problem((10, 10, 20, 10), (636, 900), ident, (200, 100)) == ""
    assert ms.geometry_problem((-1, 10, 20, 10), (636, 900), ident, (200, 100)) == "box_outside_viewer_frame"
    assert ms.geometry_problem((630, 10, 20, 10), (636, 900), ident, (2000, 1000)) == "box_outside_viewer_frame"
    assert ms.geometry_problem((190, 10, 20, 10), (636, 900), ident, (200, 100)) == "box_outside_pdf_frame"
    assert ms.geometry_problem((10, 10, 0, 10), (636, 900), ident, (200, 100)) == "box_outside_viewer_frame"
    with pytest.raises(ValueError):
        ms.extract_tile(np.zeros((100, 200), np.uint8), (190, 10, 20, 10), ident)


# --------------------------------------------------------------------------- synthetic end to end

HEADER = "#=IVTFF Eva- 2.0 M 5\n"
PAGE_TAGS = {"f1r": "H A 1 A 1", "f2r": "H A 1 A 2", "f3r": "H A 1 A 3", "f90v1": "H A 1 O 1",
             "f90v2": "H A 1 O 1", "f99r": "P A 1 R 1"}
CANVAS = {"f1r": "1001", "f2r": "1003", "f3r": "1004", "f90v1": "1002", "f90v2": "1002", "f99r": "1005"}
SHIFT = {"f90v2": 50.0}  # second panel of the same scan: different viewer frame, same photograph


def _loci():
    it = {
        "f1r": [("1,@P0", "qokal.daiin.dain.chedy"), ("2,@P0", "daiin.okal"), ("3,@P0", "daiin.okal"),
                ("4,@L0", "daiin"), ("5,@P0", "otol.daiin"), ("6,@P0", "otol.daiin"), ("7,@P0", "sar.daiin.ol"),
                ("8,@P0", "dar.daiin"), ("9,@P0", "kor.daiin"), ("10,@P0", "lor.daiin.daiin"),
                ("11,@P0", "tor.chedy"), ("12,@P0", "okol.shol.daiin"), ("13,@P0", "kes.okor"),
                ("14,@P0", "okor.chedy")],
        "f2r": [(f"{k + 1},@P0", f"ok{chr(97 + k)}.daiin") for k in range(12)],
        "f3r": [("1,@P0", "daiin.ol")],
        "f90v1": [("1,@P0", "pol.dain")],
        "f90v2": [("1,@P0", "pol.dain")],
        "f99r": [("1,@P0", "daiin")],
    }
    zl = {p: list(v) for p, v in it.items()}
    zl["f1r"][1] = ("2,@P0", "dain.okal")
    zl["f1r"][2] = ("3,@P0", "daiin,okal")
    zl["f1r"][11] = ("12,@P0", "okol,shol.daiin")  # ZL index 1 vs IT index 2 for the same daiin
    return it, zl


def _runtime():
    lines = {
        "f1r": [(["qokal", "daiin", "dain", "chedy"], 20), (["otol", "daiin"], 50), (["sar", "daiin", "ol"], 80),
                (["sar", "daiin", "ol"], 110), (["kor", "daiin"], 475), (["lor", "daiin", "daiin"], 410),
                (["tor", "chedy"], 140), (["kes", "okor", "chedy"], 170)],
        "f2r": [([f"ok{chr(97 + k)}", "daiin"], 20 + 25 * k) for k in range(12)],
        "f3r": [(["daiin", "ol"], 20)],
        "f90v1": [(["pol", "dain"], 100)],
        "f90v2": [(["pol", "dain"], 100)],
        "f99r": [(["daiin"], 20)],
    }
    out = {}
    for page, rows in lines.items():
        words = []
        for texts, y in rows:
            for n, text in enumerate(texts):
                words.append((text, 10.0 + 30 * n + (100 if page.startswith("f90v") else 0) - SHIFT.get(page, 0), float(y), 24.0, 12.0))
        out[page] = words
    return out


def _photos():
    rng = np.random.default_rng(408)
    photos = {oid: rng.integers(0, 256, size=(480, 640), dtype=np.uint8) for oid in ("1001", "1002", "1003", "1004", "1005")}
    photos["1001"][395:440, 0:200] = 128  # flat ink-free patch: identical rasters for two distinct boxes
    return photos


def _build_tree(root):
    data = root / "data"
    for sub in ("ivtff", "index", "gap-study/boxes", "atlas"):
        (data / sub).mkdir(parents=True)
    it, zl = _loci()
    for stem, loci in (("IT2a-n", it), ("ZL3b-n", zl)):
        lines = [HEADER]
        for page, entries in loci.items():
            i, l, h, q, b = PAGE_TAGS[page].split()
            lines.append(f"<{page}>  <! $Q={q} $B={b} $I={i} $L={l} $H={h}>\n")
            lines += [f"<{page}.{k}>      {body}\n" for k, body in entries]
        (data / "ivtff" / f"{stem}.txt").write_bytes("".join(lines).encode("latin-1"))
    with (data / "index/pages.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(("ivtff_page", "quire", "bifolium_in_quire", "illustration", "currier", "davis_hand", "candidate_image_oids"))
        for page, tags in PAGE_TAGS.items():
            i, l, h, q, b = tags.split()
            w.writerow((page, ord(q) - 64, b, i, l, h, CANVAS[page]))
    with (data / "index/canvases.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(("canvas_position", "pdf_page", "image_oid", "width_px", "height_px"))
        for n, oid in enumerate(sorted(set(CANVAS.values())), 1):
            w.writerow((n, n + 1, oid, 640, 480))
    grid = [[x, y] for x in range(0, 640, 20) for y in range(0, 900, 20)]
    reg = {}
    for page, oid in CANVAS.items():
        matrix = [[1.0, 0.0, SHIFT.get(page, 0.0)], [0.0, 1.0, 0.0]]
        status = "geometry_check_failed" if page == "f3r" else "ok"
        reg[page] = dict(status=status, canvas_oid=oid, view_wh=[636, 900], pdf_wh=[640, 480])
        if status == "ok":
            reg[page].update(view_to_pdf=matrix, local_check_xy=grid)
    first = {p: v for p, v in reg.items() if not p.startswith("f90v")}
    (data / "gap-study/registration.json").write_text(json.dumps(first))
    (data / "gap-study/atlas-registration-extra.json").write_text(json.dumps({p: reg[p] for p in reg if p not in first}))
    runtime = _runtime()
    atlas = []
    for page, words in runtime.items():
        vocab = sorted({t for t, *_ in words})
        records = [[vocab.index(t), x, y, w, h] for t, x, y, w, h in words]
        (data / "gap-study/boxes" / f"{page}.js").write_text(json.dumps([[[v, 1, 1, []] for v in vocab], records]))
        r = reg[page]
        for vi, (t, x, y, w, h) in enumerate(words):
            row = dict(ivtff_page=page, viewer_index=vi, dictionary_index=vocab.index(t), text=t,
                       canvas_oid=r["canvas_oid"], registration_status=r["status"], view_x=x, view_y=y,
                       view_width=w, view_height=h, raw_box=json.dumps(records[vi], separators=(",", ":")))
            if r["status"] != "ok":
                row.update(status="registration_failed", canvas_oid="")
            else:
                row["local_checkpoints"] = local_support(r, np.array([x + w / 2, y + h / 2]))
                row["status"] = "insufficient_local_support" if (page, t, y) == ("f1r", "chedy", 140.0) else "accepted"
                for k, c in enumerate(ms.to_pdf(r["view_to_pdf"], ms.box_corners(x, y, w, h))):
                    row[f"native_x{k}"], row[f"native_y{k}"] = f"{c[0]:.6f}", f"{c[1]:.6f}"
            atlas.append(row)
    fields = ["ivtff_page", "viewer_index", "dictionary_index", "text", "canvas_oid", "registration_status", "status",
              "view_x", "view_y", "view_width", "view_height", "local_checkpoints",
              *[f"native_{a}{k}" for k in range(4) for a in "xy"], "raw_box"]
    with gzip.open(data / "atlas/words.csv.gz", "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(atlas)


@pytest.fixture(scope="module")
def synthetic(tmp_path_factory):
    root = tmp_path_factory.mktemp("minim")
    _build_tree(root)
    photos = _photos()
    result = ms.run(root, photo_loader=lambda oid: photos[oid])
    ms.write_outputs(root, result)
    return root, result


def _status(result):
    return {(r["locus"], r["token_index"]): r["status"] for r in result["rows"]}


def test_label_pairs_one_row_per_written_occurrence():
    assert ms.label_pairs(["okol", "shol", "daiin"], ["okol,shol", "daiin"]) == [(2, 1)]
    assert ms.label_pairs(["daiin", "okal"], ["dain", "okal"]) == [(0, 0)]
    assert ms.label_pairs(["dain", "ol", "daiin"], ["dain", "ol,daiin"]) == [(0, 0), (2, None)]
    assert ms.label_pairs(["qokal", "daiin", "chedy"], ["qokal", "daiin", "chedy"]) == [(1, 1), (2, 2)]


def test_synthetic_shifted_tokenization_is_one_row(synthetic):
    _, result = synthetic
    rows = [r for r in result["rows"] if r["locus"] == "f1r.12,@P0"]
    assert len(rows) == 1
    assert (rows[0]["IT_index"], rows[0]["ZL_index"], rows[0]["status"]) == (2, 1, "not_plain_payload")
    assert rows[0]["locator"] == "f1r.12,@P0#IT2/ZL1"


def test_synthetic_claim_by_label_free_locus(synthetic):
    _, result = synthetic
    rows = [r for r in result["rows"] if r["locus"] in ("f1r.13,@P0", "f1r.14,@P0")]
    assert [(r["locus"], r["label"], r["status"]) for r in rows] == [
        ("f1r.14,@P0", "chedy", "index_claimed_by_multiple_loci")]
    assert rows[0]["detail"] == "shared with f1r.13,@P0"


def test_synthetic_statuses(synthetic):
    _, result = synthetic
    s = _status(result)
    assert s[("f1r.1,@P0", 1)] == s[("f1r.1,@P0", 2)] == s[("f1r.1,@P0", 3)] == "kept"
    assert s[("f1r.2,@P0", 0)] == "editions_disagree"
    assert s[("f1r.3,@P0", 0)] == "not_plain_payload"
    assert s[("f1r.4,@L0", 0)] == "not_paragraph_locus"
    assert s[("f1r.5,@P0", 1)] == s[("f1r.6,@P0", 1)] == "index_claimed_by_multiple_loci"
    assert s[("f1r.7,@P0", 1)] == "sequence_ambiguous"
    assert s[("f1r.8,@P0", 1)] == "sequence_not_found"
    assert s[("f1r.9,@P0", 1)] == "box_outside_pdf_frame"
    assert s[("f1r.10,@P0", 1)] == s[("f1r.10,@P0", 2)] == "duplicate_pixels"
    assert s[("f1r.11,@P0", 1)] == "insufficient_local_support"
    assert s[("f3r.1,@P0", 0)] == "registration_failed"
    assert s[("f90v1.1,@P0", 1)] == s[("f90v2.1,@P0", 1)] == "duplicate_physical_site"
    assert not any(r["page"] == "f99r" for r in result["rows"])  # outside the frozen groups
    disagree = next(r for r in result["rows"] if r["locus"] == "f1r.2,@P0")
    assert disagree["label"] == "" and (disagree["IT_token"], disagree["ZL_token"]) == ("daiin", "dain")


def test_synthetic_panels_are_distinct_indices_but_same_site(synthetic):
    _, result = synthetic
    a, b = (next(r for r in result["rows"] if r["page"] == p and r["label"] == "dain") for p in ("f90v1", "f90v2"))
    assert a["viewer_index"] == b["viewer_index"]  # panel-local indices coincide...
    assert a["view_x"] != b["view_x"]  # ...while viewer frames differ
    assert [a[f"native_x{k}"] for k in range(4)] == [b[f"native_x{k}"] for k in range(4)]


def test_synthetic_cap_uses_digest_order(synthetic):
    _, result = synthetic
    rows = [r for r in result["rows"] if r["page"] == "f2r"]
    assert len(rows) == 12
    expected = sorted(rows, key=lambda r: hashlib.sha256(f"minim-shot-v1/f2r/{r['viewer_index']}".encode()).hexdigest())
    assert [r["status"] for r in expected] == ["kept"] * 10 + ["over_cap"] * 2


def test_synthetic_outputs_on_disk(synthetic):
    root, result = synthetic
    _check_outputs(root)
    assert result["generated"] == 3 + 2 + 2 + 12  # f1r.1, f1r.10, f90v panels, f2r


# --------------------------------------------------------------------------- real outputs

def _read(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _check_outputs(root):
    tokens = _read(root / "data/index/minim-tokens.csv")
    selection = _read(root / "data/index/minim-selection.csv")
    kept = [r for r in tokens if r["status"] == "kept"]
    required = ("id", "status", "group", "label", "quire", "bifolium", "page", "viewer_index", "canvas_oid",
                "locator", "locus", "width", "height", "tile_sha256")
    for r in kept:
        assert all(r[c] != "" for c in required), r
        assert r["group"] in ms.GROUPS and r["label"] in ms.LABELS
        assert r["IT_token"] == r["ZL_token"] == r["label"]
        assert r["id"] == ms.tile_id(r["page"], int(r["viewer_index"]))
        raw = (root / "data/minim/tiles" / f"{r['id']}.png").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == r["tile_sha256"]
        with Image.open(io.BytesIO(raw)) as im:
            assert im.mode == "L" and im.size == (64, 32)
            assert hashlib.sha256(np.asarray(im).tobytes()).hexdigest() == r["pixel_sha256"]
    assert len({r["id"] for r in kept}) == len(kept)
    assert len({r["pixel_sha256"] for r in kept}) == len(kept)
    assert len({(r["canvas_oid"], *(r[f"native_{a}{k}"] for k in range(4) for a in "xy")) for r in kept}) == len(kept)
    assert {p.stem for p in (root / "data/minim/tiles").iterdir()} == {r["id"] for r in kept}
    cells = Counter((r["group"], r["label"], r["quire"], r["bifolium"]) for r in kept)
    assert max(cells.values(), default=0) <= ms.CAP
    assert len({r["locator"] for r in tokens}) == len(tokens)
    statuses = Counter(r["status"] for r in tokens)
    known = {"kept"} | {reason for _, reasons in ms.STAGES for reason in reasons}
    assert set(statuses) <= known
    funnel = {(r["stage"], r["reason"]): r for r in selection
              if r["section"] == "funnel" and r["group"] == "all" and r["label"] == "any"}
    assert int(funnel[("population", "recognized_occurrence")]["count"]) == len(tokens)
    for _, reasons in ms.STAGES:
        for reason in reasons:
            assert int(next(v for (s, k), v in funnel.items() if k == reason)["count"]) == statuses[reason]
    assert int(funnel[("kept", "kept")]["count"]) == len(kept)
    images = {r["stage"]: int(r["count"]) for r in selection if r["section"] == "images"}
    assert images["tiles_written"] == len(kept)
    rastered = sum(statuses[s] for s in ("kept", "over_cap", "duplicate_physical_site", "duplicate_pixels"))
    assert images["rasters_generated"] == rastered
    for group in ms.GROUPS:  # chains per group add up to the per-group population
        rows = [r for r in selection if r["section"] == "funnel" and r["group"] == group and r["label"] == "any"]
        pop = int(rows[0]["count"])
        assert pop == sum(1 for t in tokens if t["group"] == group)
        assert int(rows[-1]["count"]) == sum(1 for t in kept if t["group"] == group)


REAL = ROOT / "data/index/minim-tokens.csv"


@pytest.mark.skipif(not REAL.exists(), reason="run scripts/minim_samples.py first")
def test_real_outputs_consistent():
    _check_outputs(ROOT)


@pytest.mark.skipif(not REAL.exists(), reason="run scripts/minim_samples.py first")
@pytest.mark.skipif(not (ROOT / "data/yale/ms408-facsimile.pdf").exists(), reason="needs the gitignored facsimile; run scripts/fetch_sources.py")
def test_real_outputs_reproduce_exactly():
    result = ms.run(ROOT)
    on_disk = _read(REAL)
    assert len(on_disk) == len(result["rows"])
    for disk, fresh in zip(on_disk, result["rows"]):
        assert disk == {k: ms.fmt(fresh.get(k)) for k in ms.TOKEN_FIELDS}
    for name, raw in result["pngs"].items():
        assert (ROOT / "data/minim/tiles" / f"{name}.png").read_bytes() == raw


@pytest.mark.skipif(not REAL.exists(), reason="run scripts/minim_samples.py first")
def test_real_rows_respect_groups_and_atlas():
    pages = {r["ivtff_page"]: r for r in _read(ROOT / "data/index/pages.csv")}
    with gzip.open(ROOT / "data/atlas/words.csv.gz", "rt", newline="") as f:
        atlas = {(r["ivtff_page"], r["viewer_index"]): r for r in csv.DictReader(f)}
    for r in _read(REAL):
        assert ms.group_of(pages[r["page"]]) == r["group"]
        if r["status"] == "kept":
            a = atlas[(r["page"], r["viewer_index"])]
            assert a["status"] == "accepted" and a["text"] == r["label"] and a["canvas_oid"] == r["canvas_oid"]
            assert (a["view_width"], a["view_height"]) == (r["width"], r["height"])
