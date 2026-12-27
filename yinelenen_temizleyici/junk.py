"""Gereksiz görünen dosyaları etiketler (otomatik silmez)."""
from __future__ import annotations

from pathlib import Path

JUNK_NAMES = {"thumbs.db": "Windows küçük resim önbelleği", "desktop.ini": "Windows klasör ayar dosyası",
              ".ds_store": "macOS klasör ayar dosyası", "ehthumbs.db": "Windows küçük resim önbelleği"}
JUNK_EXT = {".tmp": "Geçici dosya", ".temp": "Geçici dosya", ".bak": "Yedek/eski kopya",
            ".old": "Yedek/eski kopya", ".crdownload": "Yarım kalmış indirme",
            ".part": "Yarım kalmış indirme", ".partial": "Yarım kalmış indirme",
            ".dmp": "Çökme dökümü", ".log": "Günlük (log) dosyası", ".chk": "Disk onarım artığı"}
TINY_IMAGE_BYTES = 5 * 1024
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}


def junk_reason(path: Path, size: int) -> str | None:
    name = path.name.lower()
    if name in JUNK_NAMES:
        return JUNK_NAMES[name]
    if name.startswith("~$"):
        return "Office geçici kilit dosyası"
    if name.startswith("._"):
        return "macOS artık dosyası"
    ext = path.suffix.lower()
    if ext in JUNK_EXT:
        return JUNK_EXT[ext]
    if size == 0:
        return "Boş dosya (0 bayt)"
    if ext in IMAGE_EXT and size < TINY_IMAGE_BYTES:
        return "Çok küçük görsel (simge/küçük resim olabilir)"
    return None
