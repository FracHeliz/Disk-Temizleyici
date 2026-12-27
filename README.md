# Yinelenen Dosya Temizleyici

Seçtiğiniz klasör veya diskteki **aynı fotoğraf ve belgeleri** bulur, gruplar halinde gösterir ve tek tuşla temizler.

## Windows'ta kullanım
1. Python kurulu değilse https://www.python.org/downloads/ adresinden kurun (kurulumda **Add python.exe to PATH** kutusunu işaretleyin).
2. **`Calistir.bat`** dosyasına çift tıklayın. Program açılır.
3. Klasör/disk seçin, **Tara**'ya basın, sonra **Seçilenleri Sil**'e basın.

İsterseniz tek dosyalık program üretin: **`Exe_Olustur.bat`** çalıştırın, `dist\YinelenenTemizleyici.exe` oluşur (Python gerektirmez).

## Güvenlik
- İçeriği birebir aynı dosyalar yinelenen sayılır (SHA-256). Her gruptan biri **tutulur**; çift tıklayarak değiştirebilirsiniz.
- Silme varsayılan olarak **Geri Dönüşüm Kutusu**'na yapılır. Kalıcı silme ayrı bir kutucuktur.
- Bir grubun tüm kopyaları asla silinmez. Windows, Program Files vb. sistem klasörleri taranmaz.

## Diğer
```
python -m yinelenen_temizleyici                          # arayüz
python -m yinelenen_temizleyici.cli KLASÖR --tur foto    # komut satırı (--sil ile siler)
pytest                                                   # testler
```
