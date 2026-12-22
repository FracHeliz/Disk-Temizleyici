"""Komut satırı: python -m yinelenen_temizleyici.cli KLASÖR [--sil]"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import core


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Yinelenen dosyaları bul ve temizle")
    ap.add_argument("klasorler", nargs="+", type=Path)
    ap.add_argument("--tur", default="hepsi", help="hepsi | foto | belge | foto+belge")
    ap.add_argument("--sil", action="store_true",
                    help="Kopyaları çöp kutusuna gönder (her gruptan biri kalır)")
    ap.add_argument("--kalici", action="store_true", help="Çöp kutusu yerine kalıcı sil (tehlikeli)")
    ap.add_argument("--evet", action="store_true", help="Onay sorma")
    a = ap.parse_args(argv)

    groups = core.find_duplicates(a.klasorler, core.category_extensions(a.tur))
    if not groups:
        print("Yinelenen dosya bulunamadı.")
        return 0
    total = 0
    for i, g in enumerate(groups, 1):
        print(f"\n[{i}] {core.human_size(g.size)} x {len(g.files)}")
        for j, f in enumerate(g.files):
            print(f"   {'TUT ' if j == 0 else 'SİL '} {f}")
        total += g.wasted
    print(f"\n{len(groups)} grup, kazanılacak alan: {core.human_size(total)}")
    if not a.sil:
        print("Silmek için --sil ekleyin.")
        return 0
    victims = [p for g in groups for p in core.default_selection(g)]
    if not a.evet and input(f"{len(victims)} dosya silinecek. Emin misiniz? [e/H] ").lower() != "e":
        print("İptal edildi.")
        return 1
    ok, errs = core.delete_files(victims, permanent=a.kalici, groups=groups)
    print(f"{len(ok)} dosya silindi, {len(errs)} hata.")
    for p, m in errs:
        print(" !", p, m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
