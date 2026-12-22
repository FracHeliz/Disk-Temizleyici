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
    if c in ("foto+belge", "medya"):
        return PHOTO_EXT | DOC_EXT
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

    @property
    def wasted(self) -> int:
        """Her gruptan biri tutulursa kazanılacak alan."""
        return self.size * (len(self.files) - 1)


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
    """Varsayılan: ilk dosya (en kısa yol) tutulur, kalanlar silinmek üzere seçilir."""
    return group.files[1:]


# ---------------------------------------------------------------- silme

def _fallback_trash_dir() -> Path:
    d = Path.home() / ".yinelenen_temizleyici_cop"
    d.mkdir(parents=True, exist_ok=True)
    return d


def move_to_trash(path: Path) -> str:
    """Dosyayı çöp kutusuna gönderir. Yöntem adını döndürür.

    send2trash varsa onu, yoksa uygulamanın kendi çöp klasörünü kullanır
    (kalıcı silme asla yapılmaz).
    """
    try:
        from send2trash import send2trash  # type: ignore
        send2trash(str(path))
        return "çöp kutusu"
    except ImportError:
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
    paths = [Path(p) for p in paths]
    selected = set(paths)
    blocked: set[Path] = set()
    if groups:
        for g in groups:
            if all(f in selected for f in g.files):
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
