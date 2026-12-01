"""Register viewer frames to the photographs embedded in the pinned Yale PDF. No text or boundary labels are used."""

import csv
import json
from functools import lru_cache

import cv2
import numpy as np
from pypdf import PdfReader

from build_indexes import DATA, OUT
from gap_assets import ASSETS, STUDY

# All residual thresholds below are in 636 x 900 viewer pixels, not in PDF or IIIF pixels.
FIT_ERROR = 2.5
MAX_MEDIAN = 1.5
MAX_P90 = 4.0
MIN_LANDMARKS = 16
LOCAL_RADIUS = 75.0
MAX_LOCAL_ERROR = 3.0
MIN_LOCAL = 2
cv2.setNumThreads(1)


def table(path, field):
    with path.open() as f:
        return {r[field]: r for r in csv.DictReader(f)}


def yale_pixels(pdf, canvas):
    page = pdf.pages[int(canvas['pdf_page']) - 1]
    if len(page.images) != 1:
        raise ValueError(f"not a single photograph: {canvas['image_oid']}")
    return np.array(page.images[0].image.convert('L'))


def features(gray):
    # Return keypoints in the original array's coordinates even when the descriptor came from a pyramid.
    scale = min(1.0, 1450 / max(gray.shape))
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale != 1 else gray
    keypoints, descriptors = cv2.SIFT_create(nfeatures=6500).detectAndCompute(small, None)
    pts = np.float32([k.pt for k in keypoints]).reshape(-1, 2)
    if len(pts):
        pts /= np.float32([small.shape[1] / gray.shape[1], small.shape[0] / gray.shape[0]])
    return pts, descriptors


def register(view, photo):
    result = {'status': 'not_enough_matches', 'pdf_wh': list(photo.shape[::-1]), 'view_wh': list(view.shape[::-1])}
    if view.shape != (900, 636):
        return dict(result, status='unexpected_view_frame')
    vp, vd = features(view); pp, pd = features(photo)
    if vd is None or pd is None or min(len(vd), len(pd)) < 2:
        return result
    bf = cv2.BFMatcher(cv2.NORM_L2)
    def good(a, b):
        return {(m.queryIdx, m.trainIdx) for m, n in bf.knnMatch(a, b, k=2) if m.distance < 0.70*n.distance}
    matches = sorted(good(vd, pd) & {(b, a) for a, b in good(pd, vd)})
    result['reciprocal_matches'] = len(matches)
    if len(matches) < 2*MIN_LANDMARKS:
        return result
    vi, pi = np.array(matches).T
    v, p = vp[vi], pp[pi]
    # Keep whole squares out of fitting; discard repeated SIFT orientations at the same two image locations.
    _, ids = np.unique(np.rint(np.column_stack((v,p))*2).astype(int), axis=0, return_index=True)
    v,p = v[ids],p[ids]
    train = (np.floor(v[:,0]/80).astype(int) + np.floor(v[:,1]/80).astype(int)) % 2 == 0
    result.update(fit_candidates=int(train.sum()), withheld=int((~train).sum()))
    if min(result['fit_candidates'],result['withheld']) < MIN_LANDMARKS:
        return result
    cv2.setRNGSeed(408)
    matrix, mask = cv2.estimateAffine2D(p[train],v[train],method=cv2.RANSAC,ransacReprojThreshold=FIT_ERROR, maxIters=3000, confidence=.999)
    if matrix is None or int(mask.sum()) < MIN_LANDMARKS:
        return dict(result,status='no_supported_affine_fit')
    result['fit_inliers'] = int(mask.sum())
    residual = np.linalg.norm(p[~train] @ matrix[:,:2].T + matrix[:,2] - v[~train], axis=1)
    med,p90 = np.percentile(residual,[50,90]); result.update(median_error=float(med),p90_error=float(p90))
    if np.linalg.det(matrix[:,:2]) <= 0 or np.linalg.cond(matrix[:,:2]) > 1.4 or med > MAX_MEDIAN or p90 > MAX_P90:
        return dict(result,status='geometry_check_failed')
    good_local = v[~train][residual <= MAX_LOCAL_ERROR]
    return dict(result,status='ok',view_to_pdf=cv2.invertAffineTransform(matrix).tolist(),local_check_xy=np.round(good_local,2).tolist())


def local_support(reg, center):
    near = np.asarray(reg['local_check_xy']).reshape(-1, 2)
    return int(np.sum(np.linalg.norm(near - center, axis=1) <= LOCAL_RADIUS))


def main():
    pages = table(OUT / 'pages.csv','ivtff_page'); canvases = table(OUT / 'canvases.csv','image_oid')
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--atlas', action='store_true', help='register the disjoint rest-of-atlas manifest')
    extended = parser.parse_args().atlas
    manifest = STUDY / 'atlas-assets-extra.csv' if extended else ASSETS
    output = 'atlas-registration-extra.json' if extended else 'registration.json'
    with manifest.open() as f:
        selection = sorted({r['page'] for r in csv.DictReader(f)})
    pdf = PdfReader(DATA / 'yale/ms408-facsimile.pdf'); results = {}
    for page in selection:
        oid = pages[page]['candidate_image_oids']; reg = {'status':'multiple_candidate_canvases'}
        if ';' not in oid:
            view = cv2.imread(str(STUDY / 'views' / f'{page}.jpg'),cv2.IMREAD_GRAYSCALE)
            if view is None:
                raise ValueError(f'{page}: invalid viewer image')
            reg = register(view, yale_pixels(pdf,canvases[oid]))
        results[page] = dict(reg,canvas_oid=oid)
    (STUDY / output).write_text(json.dumps(results,sort_keys=True,separators=(',',':'))+'\n')
    from collections import Counter
    print('registration:',dict(Counter(r['status'] for r in results.values())))


if __name__ == '__main__':
    main()
