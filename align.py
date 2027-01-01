"""Offer an initial local-plane registration only when both images support it."""


def matches(vis, ir):
    import cv2, numpy as np

    def features(path):
        img = cv2.imdecode(
            np.fromfile(path, np.uint8), cv2.IMREAD_GRAYSCALE | cv2.IMREAD_IGNORE_ORIENTATION
        )
        if img is None:
            raise ValueError("图像解码失败")
        h, w = img.shape
        ratio = min(1.0, 1100 / max(w, h))
        gray = cv2.resize(img, None, fx=ratio, fy=ratio, interpolation=cv2.INTER_AREA)
        gray = cv2.createCLAHE(clipLimit=2.0).apply(gray)
        return gray, ratio

    a, f = features(vis)
    b, g = features(ir)
    sift = cv2.SIFT_create(nfeatures=3300, contrastThreshold=0.015)
    ka, da = sift.detectAndCompute(a, None)
    if da is None:
        return []
    best = []
    for mat in (b, 255 - b):
        kb, db = sift.detectAndCompute(mat, None)
        if db is None or len(ka) < 2:
            continue
        pairs = cv2.BFMatcher().knnMatch(db, da, k=2)
        good = [m for m, n in pairs if m.distance < 0.77 * n.distance]
        if len(good) < 9:
            continue
        x = np.float32([kb[m.queryIdx].pt for m in good])
        y = np.float32([ka[m.trainIdx].pt for m in good])
        h, ok = cv2.findHomography(x, y, cv2.RANSAC, 3.0)
        if h is None or ok.sum() < 8 or ok.mean() < 0.36:
            continue
        x = x[ok.ravel() > 0]
        y = y[ok.ravel() > 0]
        if (
            cv2.contourArea(cv2.convexHull(x)) < b.size * 0.045
            or cv2.contourArea(cv2.convexHull(y)) < a.size * 0.045
        ):
            continue
        corners = np.float32([[0, 0], [0, b.shape[0]], [b.shape[1], b.shape[0]], [b.shape[1], 0]])
        transformed = cv2.perspectiveTransform(corners[None], h)[0]
        if not cv2.isContourConvex(transformed) or cv2.contourArea(transformed, oriented=True) >= 0:
            continue
        if len(x) > len(best):
            best = list(zip((x / g).tolist(), (y / f).tolist()))
    return best
