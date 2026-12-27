"""Görsel benzerlik: boyutu/çözünürlüğü farklı ama içeriği aynı fotoğraf ve videolar.

Fotoğraflar için Pillow, videolar için opencv-python-headless gerekir (isteğe bağlı).
Her dosyadan 64 bitlik "dHash" parmak izi çıkarılır; birbirine çok yakın
parmak izleri aynı içerik sayılır.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Callable

IMG_THRESHOLD = 6      # 64 bitten en fazla bu kadar farklıysa aynı fotoğraf
VID_THRESHOLD = 8      # kare başına ortalama fark
VID_POSITIONS = (0.1, 0.3, 0.5, 0.7, 0.9)

try:  # noqa: SIM105
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    Image = None
try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None


def available() -> dict[str, bool]:
    return {"foto": Image is not None, "video": cv2 is not None}


def _dhash_gray(pixels: list[int]) -> int:
    """9x8 gri piksel listesinden 64 bit."""
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | (pixels[row * 9 + col] > pixels[row * 9 + col + 1])
    return bits


def image_signature(path: Path):
    """(hash, genişlik, yükseklik) ya da None."""
    if Image is None:
        return None
    try:
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            w, h = im.size
            small = im.convert("L").resize((9, 8), Image.LANCZOS)
            return _dhash_gray(list(small.getdata())), w, h
    except Exception:  # noqa: BLE001
        return None


def video_signature(path: Path):
    """([kare hash'leri], genişlik, yükseklik, süre sn) ya da None."""
    if cv2 is None:
        return None
    cap = cv2.VideoCapture(str(path))
    try:
        n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        fps = cap.get(cv2.CAP_PROP_FPS) or 0
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if n <= 0 or fps <= 0:
            return None
        hashes = []
        for pos in VID_POSITIONS:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * pos))
            ok, frame = cap.read()
            if not ok:
                continue
            g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            g = cv2.resize(g, (9, 8), interpolation=cv2.INTER_AREA)
            hashes.append(_dhash_gray([int(v) for v in g.flatten()]))
        if len(hashes) < 3:
            return None
        return hashes, w, h, n / fps
    except Exception:  # noqa: BLE001
        return None
    finally:
        cap.release()


class _UF:
    def __init__(self):
        self.p: dict = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def _clusters(uf: _UF, keys) -> list[list]:
    out = defaultdict(list)
    for k in keys:
        out[uf.find(k)].append(k)
    return [v for v in out.values() if len(v) > 1]


def find_similar_images(paths: list[Path], progress=None, stop=None):
    """[(grup_dosyaları, {yol: (w,h)})]"""
    sigs: dict[Path, tuple[int, int, int]] = {}
    for i, p in enumerate(paths, 1):
        if stop and stop():
            return []
        s = image_signature(p)
        if s:
            sigs[p] = s
        if progress and i % 20 == 0:
            progress("Fotoğraflar inceleniyor", i, len(paths))
    # 8 parçaya böl; 7 bit veya daha az fark varsa en az bir parça aynıdır
    buckets: dict[tuple[int, int], list[Path]] = defaultdict(list)
    for p, (hv, _, _) in sigs.items():
        for c in range(8):
            buckets[(c, (hv >> (8 * c)) & 0xFF)].append(p)
    uf = _UF()
    for members in buckets.values():
        if len(members) < 2:
            continue
        for i in range(len(members)):
            a = members[i]
            for j in range(i + 1, len(members)):
                b = members[j]
                if (sigs[a][0] ^ sigs[b][0]).bit_count() <= IMG_THRESHOLD:
                    uf.union(a, b)
    return [(g, {p: (sigs[p][1], sigs[p][2]) for p in g}) for g in _clusters(uf, sigs)]


def find_similar_videos(paths: list[Path], progress=None, stop=None):
    sigs: dict[Path, tuple] = {}
    for i, p in enumerate(paths, 1):
        if stop and stop():
            return []
        s = video_signature(p)
        if s:
            sigs[p] = s
        if progress:
            progress("Videolar inceleniyor", i, len(paths))
    items = sorted(sigs, key=lambda p: sigs[p][3])
    uf = _UF()
    for i, a in enumerate(items):
        da = sigs[a][3]
        for b in items[i + 1:]:
            db = sigs[b][3]
            if db - da > max(1.0, 0.03 * da):
                break
            ha, hb = sigs[a][0], sigs[b][0]
            n = min(len(ha), len(hb))
            if n < 3:
                continue
            dist = sum((ha[k] ^ hb[k]).bit_count() for k in range(n)) / n
            if dist <= VID_THRESHOLD:
                uf.union(a, b)
    return [(g, {p: (sigs[p][1], sigs[p][2]) for p in g}) for g in _clusters(uf, sigs)]
