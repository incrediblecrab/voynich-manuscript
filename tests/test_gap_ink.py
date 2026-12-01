"""Analytic tests for scripts/gap_ink.py.

Every image is synthesised in memory; no files, labels or network input.
Run with ``python3 -m pytest tests`` or ``python3 -m unittest discover tests``.
"""

import os
import random
import sys
import unittest

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "scripts"))

import gap_ink as g  # noqa: E402

W, H = g.WIDTH, g.HEIGHT
BODY = range(g.ROW_START, g.ROW_END + 1)


def canvas(bg=255):
    return [[bg] * W for _ in range(H)]


def ink(px, x0, x1, value=0, rows=BODY):
    """Paint columns x0..x1 inclusive over the given rows."""
    for y in rows:
        for x in range(x0, x1 + 1):
            px[y][x] = value
    return px


def to_image(px, mode="L"):
    img = Image.new("L", (W, H))
    img.putdata([v for row in px for v in row])
    return img if mode == "L" else img.convert(mode)


def strokes(*spans, bg=255, value=0):
    px = canvas(bg)
    for x0, x1 in spans:
        ink(px, x0, x1, value)
    return to_image(px)


class KnownGaps(unittest.TestCase):
    def assertGap(self, r, left, right):
        self.assertEqual(r["status"], g.STATUS_GAP, r)
        self.assertEqual((r["left_px"], r["right_px"]), (left, right))
        self.assertEqual(r["gap_px"], right - left + 1)
        self.assertIsNone(r["reason"])

    def test_odd_width_centred(self):
        self.assertGap(g.measure(strokes((30, 37), (43, 50))), 38, 42)

    def test_even_width(self):
        self.assertGap(g.measure(strokes((30, 37), (42, 49))), 38, 41)

    def test_one_px_gap(self):
        self.assertGap(g.measure(strokes((30, 39), (41, 50))), 40, 40)

    def test_off_centre(self):
        self.assertGap(g.measure(strokes((20, 33), (38, 60))), 34, 37)

    def test_result_keys(self):
        r = g.measure(strokes((30, 37), (43, 50)))
        for k in ("status", "gap_px", "left_px", "right_px", "threshold"):
            self.assertIn(k, r)
        self.assertEqual(r["threshold"], 0)

    def test_rgb_input_converted(self):
        img = strokes((30, 37), (43, 50)).convert("RGB")
        self.assertGap(g.measure(img), 38, 42)

    def test_noisy_synthetic(self):
        rng = random.Random(1234)
        px = [[rng.randint(200, 235) for _ in range(W)] for _ in range(H)]
        for y in BODY:
            for x in list(range(28, 37)) + list(range(44, 53)):
                px[y][x] = rng.randint(15, 60)
        self.assertGap(g.measure(to_image(px)), 37, 43)


class Selection(unittest.TestCase):
    def test_nearer_narrow_beats_wider_far(self):
        # wide gap 30..37 (centre 33.5), narrow gap 42..43 (centre 42.5)
        r = g.measure(strokes((26, 29), (38, 41), (44, 50)))
        self.assertEqual((r["left_px"], r["right_px"]), (42, 43))
        self.assertEqual(r["gap_px"], 2)

    def test_equidistant_takes_lower_centre(self):
        # gaps 35..37 (centre 36) and 43..45 (centre 44)
        r = g.measure(strokes((30, 34), (38, 42), (46, 50)))
        self.assertEqual((r["left_px"], r["right_px"]), (35, 37))

    def test_equidistant_half_pixel_centres(self):
        # gaps 37..38 (centre 37.5) and 42..43 (centre 42.5)
        r = g.measure(strokes((30, 36), (39, 41), (44, 50)))
        self.assertEqual((r["left_px"], r["right_px"]), (37, 38))

    def test_centre_exactly_8_away_is_eligible(self):
        r = g.measure(strokes((30, 39), (57, 63)))  # gap 40..56, centre 48
        self.assertEqual(r["status"], g.STATUS_GAP)
        self.assertEqual((r["left_px"], r["right_px"], r["gap_px"]),
                         (40, 56, 17))

    def test_centre_8_5_away_is_not_eligible(self):
        r = g.measure(strokes((30, 39), (58, 63)))  # gap 40..57, centre 48.5
        self.assertEqual(r["status"], g.STATUS_EXCLUDED)
        self.assertEqual(r["reason"], g.REASON_NO_ELIGIBLE)

    def test_far_gap_beyond_window_ignored(self):
        # only flanked gap is 16..19 (centre 17.5); column 40 is solid ink
        r = g.measure(strokes((10, 15), (20, 60)))
        self.assertEqual(r["status"], g.STATUS_TOUCHING)

    def test_dark_centre_with_eligible_gap_reports_gap(self):
        # column 40 dark, gap 47..49 (centre 48) qualifies
        r = g.measure(strokes((30, 46), (50, 55)))
        self.assertEqual(r["status"], g.STATUS_GAP)
        self.assertEqual((r["left_px"], r["right_px"]), (47, 49))


class Touching(unittest.TestCase):
    def test_solid_ink_is_touching(self):
        r = g.measure(strokes((30, 50)))
        self.assertEqual(r["status"], g.STATUS_TOUCHING)
        self.assertEqual(r["gap_px"], 0)
        self.assertIsNone(r["left_px"])
        self.assertIsNone(r["right_px"])
        self.assertIsNone(r["reason"])

    def test_one_sided_left_missing(self):
        r = g.measure(strokes((40, 55)))
        self.assertEqual(r["status"], g.STATUS_EXCLUDED)
        self.assertEqual(r["reason"], g.REASON_ONE_SIDED_TOUCH)
        self.assertIsNone(r["gap_px"])

    def test_one_sided_right_missing(self):
        r = g.measure(strokes((25, 40)))
        self.assertEqual(r["status"], g.STATUS_EXCLUDED)
        self.assertEqual(r["reason"], g.REASON_ONE_SIDED_TOUCH)

    def test_isolated_centre_column(self):
        r = g.measure(strokes((40, 40)))
        self.assertEqual(r["status"], g.STATUS_EXCLUDED)
        self.assertEqual(r["reason"], g.REASON_ISOLATED_CENTER)


class MissingFlank(unittest.TestCase):
    def assertMissing(self, r):
        self.assertEqual(r["status"], g.STATUS_EXCLUDED, r)
        self.assertEqual(r["reason"], g.REASON_MISSING_FLANK)
        self.assertIsNone(r["gap_px"])

    def test_single_column_flank(self):
        self.assertMissing(g.measure(strokes((37, 37), (43, 50))))

    def test_two_column_flank_is_enough(self):
        r = g.measure(strokes((36, 37), (43, 44)))
        self.assertEqual((r["status"], r["left_px"], r["right_px"]),
                         (g.STATUS_GAP, 38, 42))

    def test_gap_runs_to_left_border(self):
        self.assertMissing(g.measure(strokes((43, 50))))

    def test_gap_runs_to_right_border(self):
        self.assertMissing(g.measure(strokes((30, 37))))

    def test_flank_with_only_two_dark_pixels(self):
        px = canvas()
        ink(px, 43, 50)
        ink(px, 30, 37, rows=range(8, 10))  # 2 body pixels per column
        self.assertMissing(g.measure(to_image(px)))

    def test_flank_with_three_dark_pixels_counts(self):
        px = canvas()
        ink(px, 43, 50)
        ink(px, 30, 37, rows=range(8, 11))  # 3 body pixels per column
        r = g.measure(to_image(px))
        self.assertEqual((r["status"], r["left_px"]), (g.STATUS_GAP, 38))

    def test_ink_only_outside_body_rows(self):
        px = canvas()
        ink(px, 43, 50)
        ink(px, 30, 37, rows=list(range(0, 8)) + list(range(33, 41)))
        self.assertMissing(g.measure(to_image(px)))

    def test_body_row_edges_inclusive(self):
        px = canvas()
        ink(px, 43, 50)
        ink(px, 30, 37, rows=[8, 32, 20])
        r = g.measure(to_image(px))
        self.assertEqual((r["status"], r["left_px"]), (g.STATUS_GAP, 38))


class Blank(unittest.TestCase):
    def test_constant_images(self):
        for v in (0, 128, 255):
            img = Image.new("L", (W, H), v)
            r = g.measure(img)
            self.assertEqual(r["status"], g.STATUS_EXCLUDED)
            self.assertEqual(r["reason"], g.REASON_CONSTANT)
            self.assertIsNone(r["threshold"])
            self.assertIsNone(r["gap_px"])

    def test_constant_excluded_regardless_of_offset(self):
        r = g.measure(Image.new("L", (W, H), 255), offset=50)
        self.assertEqual(r["reason"], g.REASON_CONSTANT)

    def test_faint_specks_outside_body_no_ink(self):
        px = canvas()
        px[0][0] = 0
        r = g.measure(to_image(px))
        self.assertEqual(r["status"], g.STATUS_EXCLUDED)
        self.assertEqual(r["reason"], g.REASON_MISSING_FLANK)

    def test_bad_size_and_offset(self):
        self.assertEqual(g.measure(Image.new("L", (80, 41), 0))["reason"],
                         g.REASON_BAD_SIZE)
        img = strokes((30, 37), (43, 50))
        self.assertEqual(g.measure(img, offset=1.5)["reason"],
                         g.REASON_BAD_OFFSET)
        self.assertEqual(g.measure(img, offset=True)["reason"],
                         g.REASON_BAD_OFFSET)


class Threshold(unittest.TestCase):
    def test_two_level_threshold_is_lower_level(self):
        img = strokes((30, 37), (43, 50), bg=200, value=50)
        r = g.measure(img)
        self.assertEqual(r["threshold"], 50)
        self.assertEqual((r["left_px"], r["right_px"]), (38, 42))

    def test_otsu_histogram_two_levels(self):
        h = [0] * 256
        h[50], h[200] = 10, 30
        self.assertEqual(g.otsu_threshold(h), 50)

    def test_otsu_tie_takes_first_maximum(self):
        # symmetric 3-level histogram: t=0 and t=100 tie exactly
        h = [0] * 256
        h[0], h[100], h[200] = 1000, 1321, 1000
        self.assertEqual(g.otsu_threshold(h), 0)
        values = [0] * 1000 + [100] * 1321 + [200] * 1000
        self.assertEqual(len(values), W * H)
        img = Image.new("L", (W, H))
        img.putdata(values)
        self.assertEqual(g.measure(img)["threshold"], 0)

    def test_otsu_constant_histogram(self):
        h = [0] * 256
        h[77] = 5
        self.assertIsNone(g.otsu_threshold(h))

    def test_offset_applied(self):
        img = strokes((30, 37), (43, 50), bg=200, value=50)
        self.assertEqual(g.measure(img, offset=10)["threshold"], 60)
        self.assertEqual(g.measure(img, offset=-10)["threshold"], 40)
        # threshold below ink: no dark columns at all
        self.assertEqual(g.measure(img, offset=-10)["reason"],
                         g.REASON_MISSING_FLANK)

    def test_offset_clamped(self):
        img = strokes((30, 37), (43, 50))
        lo = g.measure(img, offset=-1000)
        hi = g.measure(img, offset=1000)
        self.assertEqual(lo["threshold"], 0)
        self.assertEqual(lo["status"], g.STATUS_GAP)  # ink is 0, still dark
        self.assertEqual(hi["threshold"], 255)
        self.assertEqual(hi["status"], g.STATUS_TOUCHING)  # all columns dark

    def test_grey_flank_needs_positive_offset(self):
        px = canvas()
        ink(px, 30, 37, value=0)
        ink(px, 43, 50, value=150)
        img = to_image(px)
        r0 = g.measure(img)
        self.assertEqual(r0["threshold"], 0)
        self.assertEqual(r0["reason"], g.REASON_MISSING_FLANK)
        self.assertEqual(g.measure(img, offset=149)["status"],
                         g.STATUS_EXCLUDED)
        r = g.measure(img, offset=150)
        self.assertEqual((r["status"], r["left_px"], r["right_px"]),
                         (g.STATUS_GAP, 38, 42))


class IntensityInvariance(unittest.TestCase):
    MAPS = (
        lambda p: p + 40,
        lambda p: 2 * p + 10,
        lambda p: p - 10,
    )

    def base(self):
        # three levels so Otsu has a non-trivial choice; values 10..120
        px = canvas(bg=120)
        ink(px, 28, 36, value=10)
        ink(px, 44, 52, value=10)
        ink(px, 60, 62, value=70)
        return to_image(px)

    def check(self, img):
        ref = g.measure(img)
        t_ref = ref["threshold"]
        for f in self.MAPS:
            lut = [min(255, max(0, f(p))) for p in range(256)]
            out = g.measure(img.point(lut))
            self.assertEqual(out["threshold"], f(t_ref))
            for k in ("status", "gap_px", "left_px", "right_px", "reason"):
                self.assertEqual(out[k], ref[k], (k, out, ref))
        return ref

    def test_gap_invariant(self):
        ref = self.check(self.base())
        self.assertEqual((ref["status"], ref["left_px"], ref["right_px"]),
                         (g.STATUS_GAP, 37, 43))

    def test_touching_invariant(self):
        px = canvas(bg=120)
        ink(px, 30, 50, value=10)
        self.assertEqual(self.check(to_image(px))["status"],
                         g.STATUS_TOUCHING)

    def test_missing_flank_invariant(self):
        px = canvas(bg=120)
        ink(px, 44, 52, value=10)
        self.assertEqual(self.check(to_image(px))["reason"],
                         g.REASON_MISSING_FLANK)

    def test_noisy_invariant(self):
        rng = random.Random(7)
        px = [[rng.randint(95, 120) for _ in range(W)] for _ in range(H)]
        for y in BODY:
            for x in list(range(28, 37)) + list(range(44, 53)):
                px[y][x] = rng.randint(10, 30)  # p-10 stays injective
        ref = self.check(to_image(px))
        self.assertEqual(ref["status"], g.STATUS_GAP)


if __name__ == "__main__":
    unittest.main()
