"""Check undistorted, rectified pairs from a virtual headset.

Assumes parallel axes, identical symmetric projections, left image first, and a
textured scene with several depth planes. Does not read sensors or contact a device.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np


def check(points, eye_width):
    """Score mutual correspondences (xL, yL, xR, yR) in per-eye pixel coordinates."""
    points = np.asarray(points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 4 or eye_width <= 0:
        raise ValueError("Expected Nx4 pairs and a positive eye width")
    if not np.isfinite(points).all():
        raise ValueError("Invalid correspondence")
    x, y, xr, yr = points.T
    dx, dy = x - xr, np.abs(y - yr)
    aligned = (dy < 2.5) & (np.abs(dx) < eye_width * 0.2)
    inliers = dx[aligned]
    issues = []
    if len(dx) < 26:
        issues.append("too few matching features")
    if not len(dx) or np.median(dy) >= 1.5 or len(inliers) <= len(dx) * 0.7:
        issues.append("poor vertical alignment or too few inliers")
    if len(inliers):
        # The skyline projects to a small fraction of a pixel of disparity.
        # Test direction only where the displacement is resolved, and require
        # a minimum of textured foreground so a flat pair cannot pass on noise.
        resolved = inliers[np.abs(inliers) > 0.8]
        if len(resolved) < max(24, 0.25 * len(inliers)):
            issues.append("too little foreground")
        if np.count_nonzero(resolved > 0) < 0.95 * len(resolved):
            issues.append("insufficient positive parallax")
        if np.ptp(np.percentile(inliers, [20, 80])) <= eye_width * 0.0055:
            issues.append("too little variation with depth")
    return inliers, dy, issues


def correspondences(cv, pair):
    if pair is None or pair.ndim != 2 or not pair.size or pair.shape[1] % 2:
        raise ValueError("Expected an even-width side-by-side image")
    detector = cv.SIFT_create(nfeatures=3000, contrastThreshold=0.02)
    (a, u), (b, v) = [
        detector.detectAndCompute(np.ascontiguousarray(eye), None) for eye in np.hsplit(pair, 2)
    ]
    if min(len(a), len(b)) < 2:
        return np.empty((0, 4))

    def nearest(src, dst):
        matches = cv.BFMatcher(cv.NORM_L2).knnMatch(src, dst, k=2)
        return {m.queryIdx: m.trainIdx for m, n in matches if m.distance < 0.73 * n.distance}

    forward = nearest(u, v)
    back = nearest(v, u)
    pairs = [(*a[i].pt, *b[j].pt) for i, j in forward.items() if back.get(j) == i]
    return np.asarray(pairs, dtype=float).reshape(-1, 4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        import cv2 as cv
    except ImportError:
        parser.error("Install opencv-python-headless to inspect the PNG files")
    cv.setNumThreads(2)
    failed = False
    for path in args.image:
        try:
            pair = cv.imread(str(path), cv.IMREAD_GRAYSCALE)
            points = correspondences(cv, pair)
            width = pair.shape[1] // 2
            dx, dy, issues = check(points, width)
        except (ValueError, cv.error) as error:
            print(f"{path.name}: {error}")
            failed = True
            continue
        summary = f"{path.name}: {width}×{pair.shape[0]} per eye, {len(dx)}/{len(dy)} aligned"
        if len(dy):
            summary += f", median |dy| {np.median(dy):.2f} px"
        if len(dx):
            resolved = dx[np.abs(dx) > 0.8]
            summary += f", {len(resolved)} resolved ({np.count_nonzero(resolved < 0)} reversed)"
            q = np.percentile(dx, [10, 50, 90])
            summary += f", dx p10/50/90 {q[0]:.2f}/{q[1]:.2f}/{q[2]:.2f} px"
        print(summary, " / ".join(issues) if issues else "OK")
        failed |= bool(issues)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
