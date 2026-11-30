# TKYS İstemci Kurulum Paketi (Windows)

Kullanıcı bilgisayarlarına Python kurmadan TKYS'yi yüklemek için tek dosyalık kurulum paketi (`TKYS_Kurulum_<sürüm>.exe`) oluşturulur.
Paket uygulamayı PyInstaller ile derler, Inno Setup ile kurulum dosyasına çevirir. **Uygulama koduna dokunulmaz**: istemci sunucu adresini
yine `TKYS_API_URL` / `TKYS_CA_BUNDLE` ortam değişkenlerinden okur; başlatıcı (`paketleme/istemci_baslat.py`) bunları bir ayar dosyasından kurar.

Dosyalar: `paketleme/` klasörü (başlatıcı, PyInstaller tarifi `TKYS.spec`, Inno Setup betiği `kurulum.iss`, derleme betiği `istemci_paketi_olustur.ps1`, `ayarlar.ornek.ini`, `tkys.ico`).

## 1. Derleyen bilgisayar için hazırlık (bir kez)

Derleme **Windows'ta** yapılır (Linux/macOS'ta Windows `.exe`'si üretilmez).

- Projenin sanal ortamı hazır: `python -m pip install -r requirements.txt`
- PyInstaller: `python -m pip install pyinstaller`
- **Inno Setup 6.3 veya daha yeni (6 ya da 7)** (https://jrsoftware.org/isdl.php); "Tüm kullanıcılar için" kurulması önerilir. Türkçe dil dosyası (`Languages\Turkish.isl`) kurulumla gelmelidir; yoksa derleme "Turkish.isl bulunamadı" hatası verir (bu durumda Inno Setup 6 kurun).
- Sunucunun **herkese açık sertifikası** (`sertifika.pem`). Özel anahtar (`*.key`) **verilmez**; betik içinde `PRIVATE KEY` geçen dosyayı reddeder.

## 2. Paketi oluşturma

Proje klasöründe, sanal ortam açıkken. **Deneme paketi** (GO/NO-GO madde 13 kanıtı) güncel `develop`'tan; **dağıtılacak paket** yayın sırasında `v1.0.0` etiketli `main`'den yeniden üretilir (aynı komut):

    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
    .\paketleme\istemci_paketi_olustur.ps1 -Sertifika "$HOME\Desktop\sertifika.pem"

İlk satır yalnızca **o PowerShell penceresi için** betik çalıştırmaya izin verir (pencere kapanınca geçerliliği biter, sistem ayarı değişmez).
Atlanırsa Windows "...is not digitally signed. You cannot run this script on the current system" hatası verebilir.

Sunucu adresi varsayılan `https://172.24.4.66:8443`; farklıysa: `-SunucuAdresi "https://adres:8443"`.
Betik sırasıyla: sürümü `client/surum.py`'den okur → eski çıktıyı temizler → PyInstaller ile derler → paket içinde `client\assets`'in varlığını doğrular →
`ayarlar.ini` ve `sertifika.pem`'i hazırlar → Inno Setup ile `paketleme\cikti\TKYS_Kurulum_<sürüm>.exe` üretir ve **SHA256**'sını yazar.

Çıktı klasörleri (`paketleme/build`, `dist`, `hazir`, `cikti`) git dışında tutulur; kurulum dosyası repoya konmaz, ekibe dosya paylaşımıyla (SHA256 ile birlikte) iletilir.

## 3. Kurulum ve ayarlar

Kullanıcı bilgisayarında kurulum dosyası **yönetici izniyle** çalıştırılır (Program Files'a kurar). Kurulum:

- uygulamayı `C:\Program Files\TKYS` altına koyar, Başlat menüsüne ve (işaretliyse) masaüstüne **TKYS** simgesi ekler;
- sunucu adresini ve sertifikayı **sormaz**; `ayarlar.ini` ve `sertifika.pem` kurulumla birlikte gelir.

**Sunucu adresi ya da sertifika değişirse yeniden kurulum gerekmez**, yalnızca ayar dosyası düzeltilir:

    [sunucu]
    adres = https://172.24.4.66:8443
    sertifika = sertifika.pem

Ayar dosyası şu sırayla aranır (ilk bulunan kullanılır):
1. `TKYS_AYAR_DOSYASI` ortam değişkeni (deneme için);
2. `%LOCALAPPDATA%\TKYS\ayarlar.ini` (o kullanıcıya özel; yönetici izni gerekmez);
3. `C:\Program Files\TKYS\ayarlar.ini` (kurulumun yazdığı; değiştirmek için yönetici izni gerekir).

Ortamda `TKYS_API_URL` zaten tanımlıysa ayar dosyası **kullanılmaz** (geliştirici/yönetici geçersiz kılması).
Yeni sürümü eskinin üzerine kurmak yeterlidir; mevcut `ayarlar.ini` **ezilmez**, sertifika yenilenir.

## 4. Temiz bilgisayarda deneme (GO/NO-GO madde 13 kanıtı)

Python **kurulu olmayan**, projeyi hiç görmemiş bir Windows bilgisayarında:

- [ ] Kurulum dosyası çalıştı; Windows "bilinmeyen yayıncı" uyarısı verdiyse "Yine de çalıştır" ile geçildi (paket imzasızdır, bkz. bölüm 6).
- [ ] Başlat menüsü / masaüstünde **TKYS** simgesi var, logo doğru görünüyor.
- [ ] Simgeye çift tıklayınca giriş ekranı açılıyor (konsol penceresi **açılmıyor**), logo ve onay işareti görünüyor.
- [ ] Giriş yapılıyor; **Hakkında**'da istemci ve sunucu sürümü aynı (1.0.0).
- [ ] Bir rapor sayfasından **Dışa Aktar → Excel** ve **PDF** çalışıyor; PDF'te Türkçe karakterler doğru.
- [ ] Önemli: **Yardım / Hakkında, açılır kutuların ok işareti, Danışanlar sayfası** açılıyor (simge dosyaları pakete girmiş).
- [ ] `ayarlar.ini` içindeki adres bilerek bozulunca anlaşılır bir hata mesajı çıkıyor ve uygulama çökmüyor; düzeltilince açılıyor.
- [ ] Uygulama Denetim Kayıtları'nda normal giriş olarak görünüyor.
- [ ] Denetleme: `%LOCALAPPDATA%\TKYS\istemci.log` oluşuyor.
- [ ] Kaldırma (Ayarlar → Uygulamalar → TKYS) çalışıyor.

### Doğrulama kaydı (derleyen doldurur)

| Tarih | Sürüm | Derleyen | Deneme bilgisayarı | Sonuç | Not |
|---|---|---|---|---|---|
| | | | | | |

## 5. Sorun giderme

| Belirti | Neden / çözüm |
|---|---|
| "Ayar dosyası (ayarlar.ini) bulunamadı" | Mesajda bakılan yerler yazar; kurulumu yeniden çalıştırın ya da `%LOCALAPPDATA%\TKYS\ayarlar.ini` oluşturun. |
| "Sertifika dosyası bulunamadı" | `ayarlar.ini` içindeki `sertifika =` yolu yanlış ya da dosya silinmiş; kurulumu yeniden çalıştırın. |
| Açılıyor ama "sunucuya bağlanılamadı" | Ağ/VPN ya da sunucu adresi. `Test-NetConnection <adres> -Port 8443` ile bakın; adres değiştiyse `ayarlar.ini`'yi düzeltin. |
| Sertifika/SSL hatası | Sunucu sertifikası yenilenmiştir: yeni `sertifika.pem`'i uygulama klasörüne koyun (ya da paketi yeni sertifikayla yeniden üretin). |
| Hiçbir şey olmadan kapanıyor | `%LOCALAPPDATA%\TKYS\istemci.log` dosyasına bakın; derleme bilgisayarında `python -m client.login_ekrani` ile aynı hata görünüyor mu? |
| PyInstaller "module not found" | Eksik paket bu bilgisayarın sanal ortamında yok: `pip install -r requirements.txt`, sonra yeniden derleyin. |

## 6. Bilinen sınırlar

- Paket **imzasızdır**: Windows SmartScreen "bilinmeyen yayıncı" uyarısı verebilir, bazı virüs programları yanlış alarm verebilir. Kurum kod imzalama sertifikası alırsa `kurulum.iss`'e imza adımı eklenir.
- **Otomatik güncelleme yoktur**: yeni sürüm, kurulum dosyasının yeniden dağıtılmasıyla yüklenir.
- Derleme ve kurulum denemesi **Windows'ta** yapılmalıdır. CI yalnızca başlatıcının ayar kurallarını ve tariflerin projeyle tutarlılığını sınar (`tests/unit/test_istemci_paketleme.py`).
