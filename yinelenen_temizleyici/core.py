"""Yinelenen dosyaları bulma ve güvenli silme (yalnızca standart kütüphane).

Algoritma: önce dosya boyutuna göre grupla, sonra ilk 64 KB özeti, en son tam
SHA-256 özeti ile karşılaştır. Böylece yalnızca içeriği birebir aynı olan
dosyalar yinelenen sayılır.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sys
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

PHOTO_EXT = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp",
             ".heic", ".heif", ".raw", ".cr2", ".nef", ".arw", ".dng"}
DOC_EXT = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt",
           ".rtf", ".odt", ".ods", ".odp", ".csv", ".md", ".epub"}

# Sistem klasörleri: asla taranmaz.
_PROTECTED_NAMES = {
    "windows", "program files", "program files (x86)", "programdata",
    "$recycle.bin", "system volume information", "appdata", ".git",
    "node_modules", "__pycache__", ".trash", ".trashes", ".cache",
}
_PROTECTED_POSIX = ("/proc", "/sys", "/dev", "/boot", "/bin", "/sbin", "/usr",
                    "/lib", "/lib64", "/etc", "/var", "/run", "/System",
                    "/Library", "/private", "/Applications", "/snap")

VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".flv", ".webm", ".m4v", ".3gp", ".mpg", ".mpeg", ".mts"}
CHUNK = 1024 * 1024


def is_protected(path: Path) -> bool:
    """Sistem klasörü mü?"""
    p = str(path)
    if os.name != "nt":
        for pre in _PROTECTED_POSIX:
            if p == pre or p.startswith(pre + "/"):
                return True
    return any(part.lower() in _PROTECTED_NAMES for part in path.parts)


def category_extensions(category: str) -> set[str] | None:
    """'hepsi' -> None (filtre yok), 'foto', 'belge', 'foto+belge'."""
    c = category.lower()
    if c in ("hepsi", "all"):
        return None
    if c in ("foto", "fotograf", "photo"):
        return set(PHOTO_EXT)
    if c in ("belge", "doc"):
        return set(DOC_EXT)
    if c in ("video",):
        return set(VIDEO_EXT)
    if c in ("foto+video", "medya"):
        return PHOTO_EXT | VIDEO_EXT
    if c in ("foto+belge",):
        return PHOTO_EXT | DOC_EXT
    if c in ("foto+video+belge",):
        return PHOTO_EXT | VIDEO_EXT | DOC_EXT
    raise ValueError(f"Bilinmeyen kategori: {category}")


def _hash(path: str, limit: int | None = None) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        if limit is not None:
            h.update(f.read(limit))
        else:
            while chunk := f.read(CHUNK):
                h.update(chunk)
    return h.hexdigest()


@dataclass
class DuplicateGroup:
    size: int
    digest: str
    files: list[Path] = field(default_factory=list)
    kind: str = "birebir"            # birebir | benzer | gereksiz
    notes: dict = field(default_factory=dict)   # yol -> etiket metni

    @property
    def wasted(self) -> int:
        """Her gruptan biri tutulursa kazanılacak alan."""
        if self.kind == "gereksiz":
            return sum(self._sizes.get(f, 0) for f in self.files)
        if self.kind == "benzer":
            return sum(self._sizes.get(f, 0) for f in self.files[1:])
        return self.size * (len(self.files) - 1)

    _sizes: dict = field(default_factory=dict, repr=False)


def iter_files(roots: Iterable[Path], extensions: set[str] | None = None,
               min_size: int = 1, follow_hidden: bool = False,
               stop: Callable[[], bool] | None = None):
    for root in roots:
        root = Path(root)
        if root.is_file():
            yield root
            continue
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            dp = Path(dirpath)
            if stop and stop():
                return
            dirnames[:] = [d for d in dirnames
                           if not is_protected(dp / d)
                           and (follow_hidden or not d.startswith("."))]
            for name in filenames:
                if not follow_hidden and name.startswith("."):
                    continue
                p = dp / name
                if extensions is not None and p.suffix.lower() not in extensions:
                    continue
                try:
                    if p.is_symlink():
                        continue
                    if p.stat().st_size < min_size:
                        continue
                except OSError:
                    continue
                yield p


def find_duplicates(roots: Iterable[Path], extensions: set[str] | None = None,
                    min_size: int = 1,
                    progress: Callable[[str, int, int], None] | None = None,
                    stop: Callable[[], bool] | None = None) -> list[DuplicateGroup]:
    """Yinelenen dosya gruplarını döndürür (en çok yer kaplayan önce)."""
    by_size: dict[int, list[Path]] = defaultdict(list)
    count = 0
    for p in iter_files(roots, extensions, min_size, stop=stop):
        try:
            by_size[p.stat().st_size].append(p)
        except OSError:
            continue
        count += 1
        if progress and count % 200 == 0:
            progress("Dosyalar listeleniyor", count, 0)
    if progress:
        progress("Dosyalar listeleniyor", count, count)

    candidates = [(s, fs) for s, fs in by_size.items() if len(fs) > 1]
    total = sum(len(fs) for _, fs in candidates)
    done = 0
    groups: list[DuplicateGroup] = []
    for size, files in candidates:
        by_head: dict[str, list[Path]] = defaultdict(list)
        for p in files:
            if stop and stop():
                return groups
            try:
                by_head[_hash(str(p), 65536)].append(p)
            except OSError:
                pass
        for same_head in by_head.values():
            if len(same_head) < 2:
                done += len(same_head)
                continue
            by_full: dict[str, list[Path]] = defaultdict(list)
            for p in same_head:
                if stop and stop():
                    return groups
                try:
                    by_full[_hash(str(p))].append(p)
                except OSError:
                    pass
                done += 1
                if progress:
                    progress("İçerik karşılaştırılıyor", done, total)
            for digest, fs in by_full.items():
                if len(fs) > 1:
                    fs.sort(key=lambda x: (len(x.parts), str(x)))
                    groups.append(DuplicateGroup(size, digest, fs))
    groups.sort(key=lambda g: g.wasted, reverse=True)
    return groups


def default_selection(group: DuplicateGroup) -> list[Path]:
    """ÖNERİ (kullanıcı onaylamadan silinmez): ilk dosya tutulur, kalanlar önerilir.
    Gereksiz grubunda hepsi önerilir."""
    return list(group.files) if group.kind == "gereksiz" else group.files[1:]


def find_all(roots, extensions=None, min_size=1, progress=None, stop=None,
             similar: bool = True, junk: bool = True):
    """Birebir aynılar + görsel olarak benzerler + gereksizler. (gruplar, uyarılar)"""
    from . import junk as junk_mod, similar as sim
    roots = [Path(r) for r in roots]
    warnings: list[str] = []
    groups = find_duplicates(roots, extensions, min_size, progress, stop)
    for g in groups:
        for i, f in enumerate(g.files):
            g.notes[f] = "Tut (önerilen)" if i == 0 else "Birebir kopya"
    in_exact_extra = {f for g in groups for f in g.files[1:]}

    if similar:
        av = sim.available()
        media = [p for p in iter_files(roots, extensions, min_size, stop=stop) if p not in in_exact_extra]
        imgs = [p for p in media if p.suffix.lower() in PHOTO_EXT and p.suffix.lower() not in {".heic", ".heif", ".raw", ".cr2", ".nef", ".arw", ".dng"}]
        vids = [p for p in media if p.suffix.lower() in VIDEO_EXT]
        if imgs and not av["foto"]:
            warnings.append("Benzer fotoğraf eşleştirme için 'pip install pillow' gerekli.")
            imgs = []
        if vids and not av["video"]:
            warnings.append("Benzer video eşleştirme için 'pip install opencv-python-headless' gerekli.")
            vids = []
        found = []
        if imgs:
            found += [(g, m, "foto") for g, m in sim.find_similar_images(imgs, progress, stop)]
        if vids:
            found += [(g, m, "video") for g, m in sim.find_similar_videos(vids, progress, stop)]
        for files, dims, typ in found:
            sizes = {}
            for f in files:
                try:
                    sizes[f] = f.stat().st_size
                except OSError:
                    sizes[f] = 0
            files.sort(key=lambda f: (dims[f][0] * dims[f][1], sizes[f]), reverse=True)
            g = DuplicateGroup(sizes[files[0]], "", files, kind="benzer")
            g._sizes = sizes
            for i, f in enumerate(files):
                w, h = dims[f]
                g.notes[f] = ("Tut (en yüksek kalite) " if i == 0 else "Benzer, daha düşük kalite ") + f"{w}x{h}"
            groups.append(g)

    if junk:
        jf, js, notes = [], {}, {}
        for p in iter_files(roots, extensions=None, min_size=0, follow_hidden=True, stop=stop):
            try:
                sz = p.stat().st_size
            except OSError:
                continue
            r = junk_mod.junk_reason(p, sz)
            if r:
                jf.append(p); js[p] = sz; notes[p] = r
        if jf:
            g = DuplicateGroup(0, "", jf, kind="gereksiz", notes=notes)
            g._sizes = js
            groups.append(g)
    order = {"birebir": 0, "benzer": 1, "gereksiz": 2}
    groups.sort(key=lambda g: (order[g.kind], -g.wasted))
    return groups, warnings


# ---------------------------------------------------------------- silme

def _fallback_trash_dir() -> Path:
    d = Path.home() / ".yinelenen_temizleyici_cop"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _windows_recycle(path: Path) -> None:
    """send2trash olmadan Windows Geri Dönüşüm Kutusu'na gönder (ctypes)."""
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _pack_ = 1 if ctypes.sizeof(ctypes.c_void_p) == 4 else 0
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                    ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                    ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

    FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 3, 0x4, 0x10, 0x40, 0x400
    op = SHFILEOPSTRUCTW()
    op.wFunc = FO_DELETE
    op.pFrom = str(Path(path).resolve()) + "\0"   # çift sonlandırıcı (biri Python ekler)
    op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
    res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))  # type: ignore[attr-defined]
    if res != 0 or op.fAnyOperationsAborted:
        raise OSError(f"Geri Dönüşüm Kutusu'na gönderilemedi (kod {res})")


def move_to_trash(path: Path) -> str:
    """Dosyayı çöp kutusuna gönderir. Yöntem adını döndürür.

    Sıra: send2trash -> Windows kabuk API'si (ctypes) -> uygulamanın kendi çöp
    klasörü. Kalıcı silme asla yapılmaz.
    """
    try:
        from send2trash import send2trash  # type: ignore
        send2trash(str(path))
        return "çöp kutusu"
    except ImportError:
        pass
    if sys.platform.startswith("win"):
        _windows_recycle(path)
        return "Geri Dönüşüm Kutusu"
    dest_dir = _fallback_trash_dir() / time.strftime("%Y%m%d-%H%M%S")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / path.name
    i = 1
    while dest.exists():
        dest = dest_dir / f"{path.stem}_{i}{path.suffix}"
        i += 1
    shutil.move(str(path), str(dest))
    return f"uygulama çöp klasörü ({dest_dir})"


def delete_files(paths: Iterable[Path], permanent: bool = False,
                 groups: list[DuplicateGroup] | None = None) -> tuple[list[Path], list[tuple[Path, str]]]:
    """Dosyaları siler. Dönüş: (silinenler, [(hatalı, mesaj)]).

    Güvenlik: bir grubun tüm kopyaları asla silinmez; en az biri kalır.
    """
    paths = list(dict.fromkeys(Path(p) for p in paths))
    selected = set(paths)
    blocked: set[Path] = set()
    if groups:
        for g in groups:
            if g.kind != "gereksiz" and all(f in selected for f in g.files):
                keep = g.files[0]
                blocked.add(keep)
    ok: list[Path] = []
    errors: list[tuple[Path, str]] = []
    for p in paths:
        if p in blocked:
            errors.append((p, "Grubun son kopyası korundu"))
            continue
        if is_protected(p):
            errors.append((p, "Sistem klasörü, atlandı"))
            continue
        try:
            if permanent:
                p.unlink()
            else:
                move_to_trash(p)
            ok.append(p)
        except Exception as e:  # noqa: BLE001
            errors.append((p, str(e)))
    return ok, errors


def human_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n} B"


def list_drives() -> list[str]:
    """Bilgisayardaki diskler/bölümler (taramak için başlangıç noktaları)."""
    if sys.platform.startswith("win"):
        import string
        return [f"{c}:\\" for c in string.ascii_uppercase if os.path.exists(f"{c}:\\")]
    roots = [str(Path.home())]
    for base in ("/Volumes", "/media", "/mnt"):
        if os.path.isdir(base):
            for sub in sorted(os.listdir(base)):
                full = os.path.join(base, sub)
                if os.path.isdir(full):
                    roots.append(full)
    return roots
