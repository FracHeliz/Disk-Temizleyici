import os
from pathlib import Path

from yinelenen_temizleyici import core


def mk(p: Path, data: bytes):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)


def test_find_and_delete(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    monkeypatch.setattr(core, "move_to_trash", lambda p: p.unlink())
    mk(tmp_path / "a/foto.jpg", b"AAAA" * 100)
    mk(tmp_path / "b/foto_kopya.jpg", b"AAAA" * 100)
    mk(tmp_path / "b/baska.jpg", b"AAAB" * 100)   # aynı boyut, farklı içerik
    mk(tmp_path / "c/belge.txt", b"merhaba")
    mk(tmp_path / "c/belge2.txt", b"merhaba")
    mk(tmp_path / "c/bos.txt", b"")
    groups = core.find_duplicates([tmp_path], None)
    assert len(groups) == 2
    assert all(len(g.files) == 2 for g in groups)
    victims = [p for g in groups for p in core.default_selection(g)]
    ok, errs = core.delete_files(victims, groups=groups)
    assert len(ok) == 2 and not errs
    assert (tmp_path / "a/foto.jpg").exists()
    assert not (tmp_path / "b/foto_kopya.jpg").exists()
    assert (tmp_path / "b/baska.jpg").exists()


def test_never_delete_all_copies(tmp_path):
    mk(tmp_path / "x/1.txt", b"zzz")
    mk(tmp_path / "y/2.txt", b"zzz")
    groups = core.find_duplicates([tmp_path], None)
    ok, errs = core.delete_files(groups[0].files, permanent=True, groups=groups)
    assert len(ok) == 1 and len(errs) == 1
    assert sum(p.exists() for p in groups[0].files) == 1


def test_category_filter(tmp_path):
    mk(tmp_path / "a.jpg", b"1")
    mk(tmp_path / "b.jpg", b"1")
    mk(tmp_path / "a.bin", b"1")
    mk(tmp_path / "b.bin", b"1")
    g = core.find_duplicates([tmp_path], core.category_extensions("foto"))
    assert len(g) == 1 and all(f.suffix == ".jpg" for f in g[0].files)


def test_protected():
    assert core.is_protected(Path("/usr/lib/x"))
    assert core.is_protected(Path("C:/Windows/System32"))
    assert not core.is_protected(Path("/home/u/Resimler"))


def test_junk_labels(tmp_path):
    from yinelenen_temizleyici import junk
    assert junk.junk_reason(Path("Thumbs.db"), 10)
    assert junk.junk_reason(Path("a.tmp"), 10)
    assert junk.junk_reason(Path("a.txt"), 0)
    assert junk.junk_reason(Path("a.txt"), 100) is None


def test_similar_images(tmp_path):
    import pytest
    pytest.importorskip("PIL")
    from PIL import ImageDraw, Image
    im = Image.new("RGB", (400, 300), "white")
    d = ImageDraw.Draw(im)
    d.ellipse((20, 20, 200, 200), fill="red")
    d.rectangle((220, 100, 380, 280), fill="blue")
    im.save(tmp_path / "a.png")
    im.resize((100, 75)).save(tmp_path / "b.png")
    groups, _ = core.find_all([tmp_path], None, junk=False)
    sim = [g for g in groups if g.kind == "benzer"]
    assert len(sim) == 1 and sim[0].files[0].name == "a.png"
