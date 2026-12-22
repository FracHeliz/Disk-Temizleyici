# Yinelenen Dosya Temizleyici

Seçtiğiniz klasör, disk veya bölümdeki **aynı fotoğraf ve belgeleri** (içeriği birebir aynı dosyaları) bulur, gruplar halinde gösterir ve tek tuşla temizler.

## Nasıl çalışır
- Dosyalar önce boyuta, sonra ilk 64 KB'a, en son tam SHA-256 özetine göre karşılaştırılır. Yalnızca içeriği birebir aynı dosyalar yinelenen sayılır (isim farklı olsa da).
- Her gruptan bir kopya (en kısa yollu) otomatik olarak **tutulur**; kalanlar silinmek üzere işaretlenir. Çift tıklayarak değiştirebilirsiniz.
- Silme **varsayılan olarak çöp kutusuna** yapılır (geri alınabilir). Kalıcı silme ayrı bir seçenektir.
- Bir grubun tüm kopyaları asla silinmez. Windows, Program Files, /usr, /System, .git gibi sistem klasörleri taranmaz.

## Kurulum ve çalıştırma
```
pip install -r requirements.txt     # çöp kutusu desteği için (send2trash)
python -m yinelenen_temizleyici     # arayüz (Tkinter; Python ile birlikte gelir)
```
Komut satırı:
```
python -m yinelenen_temizleyici.cli ~/Resimler --tur foto          # sadece listele
python -m yinelenen_temizleyici.cli ~/Resimler --tur foto --sil    # çöp kutusuna gönder
```
Türler: `hepsi`, `foto`, `belge`, `foto+belge`.

Test: `pip install pytest && pytest`
