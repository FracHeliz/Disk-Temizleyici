# Yinelenen Dosya Temizleyici

Seçtiğiniz klasör veya diskteki **aynı fotoğraf ve belgeleri** bulur, gruplar halinde gösterir ve tek tuşla temizler.

## Windows'ta kullanım
1. Python kurulu değilse https://www.python.org/downloads/ adresinden kurun (kurulumda **Add python.exe to PATH** kutusunu işaretleyin).
2. **`Calistir.bat`** dosyasına çift tıklayın. Program açılır.
3. Klasör/disk seçin, **Tara**'ya basın, sonra **Seçilenleri Sil**'e basın.

İnternet/Python yoksa: GitHub **Releases** sayfasındaki hazır `YinelenenTemizleyici.exe` dosyasını indirip çalıştırın (Python gerektirmez). Kendiniz üretmek isterseniz `Exe_Olustur.bat` çalıştırın.

## Neleri bulur?
Sonuçlar üç başlıkta etiketlenir. **Hiçbir şey kendiliğinden seçilmez ve silinmez**; siz bakıp karar verirsiniz (çift tıkla = Sil/Sakla, ya da **Önerilenleri seç**).
- **Birebir aynı:** içeriği tıpatıp aynı dosyalar (SHA-256), fotoğraf, video ve belgeler.
- **Benzer:** boyutu/çözünürlüğü farklı ama aynı görüntü olan fotoğraf ve videolar. En yüksek kalitelisi "Tut" diye önerilir.
- **Gereksiz görünen:** geçici dosyalar (.tmp, ~$...), Thumbs.db, yarım indirmeler, .bak, .log, boş dosyalar, çok küçük görseller.

## Güvenlik
- Her gruptan biri her zaman korunur.
- Silme varsayılan olarak **Geri Dönüşüm Kutusu**'na yapılır. Kalıcı silme ayrı bir kutucuktur.
- Bir grubun tüm kopyaları asla silinmez. Windows, Program Files vb. sistem klasörleri taranmaz.

## Diğer
```
python -m yinelenen_temizleyici                          # arayüz
python -m yinelenen_temizleyici.cli KLASÖR --tur foto    # komut satırı (--sil ile siler)
pytest                                                   # testler
```
