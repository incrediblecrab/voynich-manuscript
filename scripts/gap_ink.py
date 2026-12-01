"""Label-blind ink-gap estimator for 81x41 grayscale crops.

The estimator looks only at pixel intensities. It never reads file names,
image metadata, labels, source boxes or transcripts, and it does no file or
network I/O.

Geometry: the crop is 81 px wide and 41 px tall. The intended juncture is at
column x = 40, and the baseline body is vertically centred, so the ink rows
are 8..32 inclusive.

Algorithm
---------
1. Convert to 8-bit grayscale (``PIL`` mode ``"L"``).
2. Otsu threshold over the 256-bin histogram of the whole crop. Class 0 is
   ``value <= t``. The between-class variance is compared with exact integer
   arithmetic, and only a strictly larger value replaces the current best, so
   the *first* (lowest) ``t`` reaching the maximum wins. Any ``t`` that leaves
   a class empty is skipped, so a constant image has no threshold and is
   excluded.
3. Effective threshold = ``clamp(otsu + offset, 0, 255)``.
4. A column is *dark* when at least 3 pixels in rows 8..32 are
   ``<= effective threshold``.
5. Candidate gaps are maximal runs ``[a, b]`` of non-dark columns. A run is
   *supported* when columns ``a-2, a-1`` and ``b+1, b+2`` all exist inside
   the image and are dark (>= 2 contiguous dark flank columns on each side).
   A run that reaches the image border is therefore never supported.
6. Eligible runs are supported runs whose centre ``(a+b)/2`` lies within 8 px
   of 40 (inclusive). The selected run is the one whose centre is nearest 40,
   with ties going to the lower centre. Gap width is never maximised.
7. If no run is eligible and column 40 is *supported dark* (it belongs to a
   run of >= 2 contiguous dark columns), the result is touching (gap 0),
   but only when both the left window 32..39 and the right window 41..48
   contain dark support (a run of >= 2 contiguous dark columns inside the
   window). Otherwise the crop is excluded with a reason.

Return value
------------
``measure`` always returns a dict with the keys

* ``status``: ``"gap"``, ``"touching"`` or ``"excluded"``
* ``gap_px``: width of the selected gap in px (``0`` for touching, ``None``
  if excluded)
* ``left_px`` / ``right_px``: first and last non-dark column of the selected
  gap (inclusive, so ``gap_px == right_px - left_px + 1``), ``None`` for
  touching or excluded
* ``threshold``: effective (offset-applied and clamped) threshold, or
  ``None`` when it cannot be computed (constant image or bad input)
* ``reason``: ``None`` unless excluded, then one of the ``REASON_*``
  constants

The extra ``reason`` key holds the exclusion reason.
"""

from __future__ import annotations

from PIL import Image

WIDTH = 81
HEIGHT = 41
CENTER_X = 40
ROW_START = 8
ROW_END = 32  # inclusive
MIN_DARK_PIXELS = 3
MIN_FLANK = 2
MAX_CENTER_DIST = 8
TOUCH_WINDOW = 8

STATUS_GAP = "gap"
STATUS_TOUCHING = "touching"
STATUS_EXCLUDED = "excluded"

REASON_BAD_SIZE = "bad_size"
REASON_BAD_OFFSET = "bad_offset"
REASON_CONSTANT = "constant_image"
REASON_MISSING_FLANK = "missing_flank"
REASON_ISOLATED_CENTER = "isolated_center_ink"  # col 40 dark, no dark neighbour
REASON_ONE_SIDED_TOUCH = "one_sided_touch"
REASON_NO_ELIGIBLE = "no_eligible_interval"  # flanked gap, centre > 8 px out


def otsu_threshold(histogram):
    """Return the first Otsu threshold for a 256-bin histogram, or None.

    Class 0 is ``value <= t``. Exact integer comparison of
    ``(n1*S0 - n0*S1)^2 / (n0*n1)``, which is proportional to the
    between-class variance for a fixed pixel total. A strict ``>`` keeps the
    first maximum. Returns None when no ``t`` gives two non-empty classes,
    which means the image is constant.
    """
    if len(histogram) != 256:
        raise ValueError("histogram must have 256 bins")
    total_n = sum(histogram)
    total_s = sum(i * c for i, c in enumerate(histogram))
    best_t = None
    best_num = 0
    best_den = 1
    n0 = 0
    s0 = 0
    for t in range(256):
        n0 += histogram[t]
        s0 += t * histogram[t]
        n1 = total_n - n0
        if n0 == 0 or n1 == 0:
            continue
        s1 = total_s - s0
        diff = n1 * s0 - n0 * s1
        num = diff * diff
        den = n0 * n1
        # num/den > best_num/best_den  <=>  num*best_den > best_num*den
        if best_t is None or num * best_den > best_num * den:
            best_t = t
            best_num = num
            best_den = den
    return best_t


def _result(status, threshold, reason=None, gap_px=None, left_px=None,
            right_px=None):
    return {
        "status": status,
        "gap_px": gap_px,
        "left_px": left_px,
        "right_px": right_px,
        "threshold": threshold,
        "reason": reason,
    }


def _dark_columns(pixels, threshold):
    dark = []
    for x in range(WIDTH):
        count = 0
        for y in range(ROW_START, ROW_END + 1):
            if pixels[y * WIDTH + x] <= threshold:
                count += 1
        dark.append(count >= MIN_DARK_PIXELS)
    return dark


def _runs(flags, value):
    """Maximal runs [a, b] (inclusive) where flags[i] == value."""
    runs = []
    start = None
    for i, f in enumerate(flags):
        if f == value:
            if start is None:
                start = i
        elif start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(flags) - 1))
    return runs


def _has_dark_support(dark, lo, hi):
    """True if columns lo..hi (inclusive) contain >= MIN_FLANK contiguous dark."""
    run = 0
    for x in range(lo, hi + 1):
        if dark[x]:
            run += 1
            if run >= MIN_FLANK:
                return True
        else:
            run = 0
    return False


def _supported(dark, a, b):
    if a - MIN_FLANK < 0 or b + MIN_FLANK > WIDTH - 1:
        return False
    return (all(dark[x] for x in range(a - MIN_FLANK, a))
            and all(dark[x] for x in range(b + 1, b + 1 + MIN_FLANK)))


def measure(image: Image.Image, offset=0) -> dict:
    """Estimate the ink gap at the x=40 juncture of an 81x41 crop."""
    if isinstance(offset, bool) or not isinstance(offset, int):
        return _result(STATUS_EXCLUDED, None, REASON_BAD_OFFSET)
    if image.size != (WIDTH, HEIGHT):
        return _result(STATUS_EXCLUDED, None, REASON_BAD_SIZE)

    gray = image.convert("L")
    pixels = gray.tobytes()
    histogram = [0] * 256
    for p in pixels:
        histogram[p] += 1

    otsu = otsu_threshold(histogram)
    if otsu is None:
        return _result(STATUS_EXCLUDED, None, REASON_CONSTANT)
    threshold = max(0, min(255, otsu + offset))

    dark = _dark_columns(pixels, threshold)

    # Doubled-integer centres: centre = (a+b)/2, so |centre-40| <= 8 means
    # |a+b-80| <= 16.
    eligible = []
    for a, b in _runs(dark, False):
        dist2 = abs(a + b - 2 * CENTER_X)
        if dist2 <= 2 * MAX_CENTER_DIST and _supported(dark, a, b):
            eligible.append((dist2, a + b, a, b))
    if eligible:
        _, _, a, b = min(eligible)
        return _result(STATUS_GAP, threshold, gap_px=b - a + 1,
                       left_px=a, right_px=b)

    if not dark[CENTER_X]:
        # Column 40 sits in a non-dark run that is not eligible: either its
        # flanks are missing, or it is flanked but its centre is too far out.
        for a, b in _runs(dark, False):
            if a <= CENTER_X <= b:
                if _supported(dark, a, b):
                    return _result(STATUS_EXCLUDED, threshold,
                                   REASON_NO_ELIGIBLE)
                break
        return _result(STATUS_EXCLUDED, threshold, REASON_MISSING_FLANK)

    center_supported = (
        (CENTER_X > 0 and dark[CENTER_X - 1])
        or (CENTER_X < WIDTH - 1 and dark[CENTER_X + 1])
    )
    if not center_supported:
        return _result(STATUS_EXCLUDED, threshold, REASON_ISOLATED_CENTER)

    left_ok = _has_dark_support(dark, CENTER_X - TOUCH_WINDOW, CENTER_X - 1)
    right_ok = _has_dark_support(dark, CENTER_X + 1, CENTER_X + TOUCH_WINDOW)
    if left_ok and right_ok:
        return _result(STATUS_TOUCHING, threshold, gap_px=0)
    return _result(STATUS_EXCLUDED, threshold, REASON_ONE_SIDED_TOUCH)
