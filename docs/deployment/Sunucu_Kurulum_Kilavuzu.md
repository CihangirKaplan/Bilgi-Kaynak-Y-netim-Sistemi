# TKYS Sunucu Kurulum Kılavuzu (Windows)

Bu kılavuz, merkezdeki bir masaüstü bilgisayarı TKYS sunucusu yapmak içindir.
Sunucu bilgisayarında PostgreSQL ve FastAPI sunucusu çalışır; diğer bilgisayarlar
yalnızca istemci uygulamasını çalıştırır ve ağdan sunucuya bağlanır.

Komutlar PowerShell içindir. Sırayla ilerleyin; bir adım hata verirse sonrakine geçmeyin.

## 1. Gereksinimler (yalnızca sunucu bilgisayarı)

- Windows 10 veya 11
- Python 3.12 veya üstü (kurarken "Add python.exe to PATH" kutusunu işaretleyin)
- PostgreSQL 16 veya üstü (kurulumda belirlediğiniz `postgres` parolasını not edin)
- Git
- Bilgisayarın ağda sabit bir adresi olması (aşağıdaki 7. adım)

## 2. Projeyi indirin

    git clone https://github.com/CihangirKaplan/Bilgi-Kaynak-Y-netim-Sistemi.git
    cd Bilgi-Kaynak-Y-netim-Sistemi
    git checkout develop

## 3. Sanal ortam ve bağımlılıklar

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt

**Yeni bir PowerShell penceresi açtığınızda** bu ayarlar kaybolur; komutlar "`requests`/modül bulunamadı" ya da "betik çalıştırma kapalı" hatası verir.
Her yeni pencerede önce şunları yapın:

    cd C:\TKYS
    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
    .\.venv\Scripts\Activate.ps1

(`Set-ExecutionPolicy` yalnızca o pencere için geçerlidir; bilgisayarın genel ayarını değiştirmez.) Pencere `C:\Windows\system32` içinde açıldıysa
`.env` ve `scripts\...` dosyaları bulunamaz: önce `cd C:\TKYS` yapın. İstemciyi sunucu bilgisayarında denemek için ayrıca
`$env:TKYS_API_URL` (örn. `https://172.24.4.66:8443`) ve `$env:TKYS_CA_BUNDLE` (sertifika dosyasının yolu) tanımlanır.

## 4. Veritabanı ve `.env`

Boş veritabanını oluşturun:

    psql -U postgres -c "CREATE DATABASE tkys;"

`psql` bulunamazsa PostgreSQL'in `bin` klasörünün tam yolunu kullanın
(örn. `& "C:\Program Files\PostgreSQL\18\bin\psql.exe" ...`).

`.env` dosyasını hazırlayın:

    Copy-Item .env.example .env
    python -c "import secrets; print(secrets.token_urlsafe(48))"

`.env` içindeki `DB_NAME` alanına oluşturduğunuz veritabanının adını (`tkys`; `.env.example` içindeki `crkys` eski örnek addır),
`DB_PASSWORD` alanına PostgreSQL parolanızı, `JWT_SECRET` alanına
yukarıda üretilen değeri yazın. `.env` dosyasını kimseyle paylaşmayın ve GitHub'a göndermeyin.

## 5. Tabloları oluşturun

    python -m alembic upgrade head
    python -m alembic current

Son komut `(head)` ile biten bir sürüm göstermelidir.

`alembic current` yalnızca "hangi sürümdeyim" bilgisini verir. Tabloların gerçekten doğru kurulduğunu da doğrulayın:

    python scripts/sema_dogrula.py

Beklenen son satır: `SONUÇ: ŞEMA UYUMLU.` (araç ayrıntıları aşağıdaki "Veritabanı şeması kontrolü" bölümünde.)

## 6. İlk yönetici hesabı

Canlı veritabanında **`scripts/ilk_kurulum.py` çalıştırmayın**: bilinen parolalı test kullanıcıları ekler.
Onun yerine:

    python scripts/ilk_admin_olustur.py

Betik `admin` kullanıcısını oluşturur ve rastgele bir **geçici parolayı ekrana bir kez** yazar.
Parolayı hemen not edin; ilk girişte yeni parola belirlemeniz istenir. Veritabanında zaten
bir ADMIN varsa betik hiçbir şey eklemez. Diğer kullanıcıları ve rolleri, admin ile giriş yaptıktan
sonra uygulamadaki Kullanıcı & Personel ekranından ekleyin.

**Uygulamadan yönetici (ADMIN) hesabı açılamaz** (bilerek; güvenlik için yalnızca sunucu bilgisayarında açılır).
İkinci bir yönetici gerekiyorsa sunucu bilgisayarında şunu çalıştırın:

    python scripts/ilk_admin_olustur.py --ek-yonetici

Araç mevcut yöneticileri gösterir, yeni kullanıcı adını sorar ve **EVET** yazarak onayınızı ister. Ardından rastgele bir
geçici parolayı **bir kez** yazar; hesap ilk girişte yeni parola belirlemek zorundadır ve olay denetim kaydına yazılır.

### Yönetici parolasını unuttuysanız

Normal kullanıcılar giriş ekranındaki **Şifremi unuttum** ile talep açar, bir yönetici parolayı sıfırlar.
**Yönetici (ADMIN) hesaplarının parolası uygulamadan sıfırlanamaz; başka bir yönetici de sıfırlayamaz.** Bir yöneticinin başka bir
yönetici hesabını ele geçirmesi (ve işlemlerin onun adıyla görünmesi) engellensin diye bu iş yalnızca **sunucu bilgisayarında**
şu araçla yapılır (veritabanı ayarlarına erişim gerektirdiği için yalnızca sistem sorumlusu yapabilir):

- Kolay yol: sunucu bilgisayarında `scripts\windows\admin_parola_kurtar.bat` dosyasına çift tıklayın.
- Ya da proje klasöründe: `python scripts/admin_parola_kurtar.py`

Araç yönetici hesaplarını listeler, hangisi olduğunu sorar, **işlemi yapan kişinin adını soyadını** ister ve **EVET** yazarak
onayınızı ister. Ardından rastgele bir geçici parolayı ekrana **bir kez** yazar; hemen not edin. Uygulamaya bu parolayla giriş yapın,
ekran sizden yeni parola belirlemenizi ister. **Geçici parola 48 saat geçerlidir** (`.env` içindeki `GECICI_PAROLA_GECERLILIK_SAAT`
ile değiştirilebilir); bu sürede giriş yapılmazsa araç yeniden çalıştırılır. Araç hatalı giriş kilidini de kaldırır, bekleyen
parola talebini kapatır ve olayı denetim kaydına (`PASSWORD_RESET`) yazar. **Kimin yaptığı** (ad soyad, sunucudaki kullanıcı, bilgisayar
adı, zaman) proje klasöründeki `logs/admin_kurtarma.log` dosyasına eklenir; bu dosyayı silmeyin ve yedeklerinize dahil edin.
Yalnızca yönetici (ADMIN) hesapları için çalışır; diğer kullanıcıların parolasını yönetici uygulamadan sıfırlar. Yönetici hesabı için
giriş ekranından parola talebi de açılamaz (uygulama sunucudaki araca yönlendirir).

**Öneri:** Sistemde her zaman en az **iki** yönetici hesabı bulundurun; biri yokken ya da parolasını unutmuşken diğeri sistemi
yönetmeye devam eder. Parola unutulursa yine yukarıdaki araç sunucuda çalıştırılır. İkinci yönetici,
yukarıdaki `--ek-yonetici` seçeneğiyle sunucu bilgisayarında açılır.

### Acil durum: yönetici hesabına kimse giremiyorsa

Sırayla şu iki yola bakın; ilk yol yeterliyse ikincisine gerek kalmaz.

1. **Yönetici şifresini unuttuysa (başka yönetici olsa bile).** Yönetici parolası uygulamadan sıfırlanamadığı için sunucu
   bilgisayarında kurtarma aracı çalıştırılır (`scripts\windows\admin_parola_kurtar.bat`). Araç bütün yöneticileri listeler,
   işlemi yapan kişinin adını ister, biri seçilip kurtarılır; geçici parola 48 saat geçerlidir. Aracı çalıştıran kişi
   `logs/admin_kurtarma.log` dosyasına kaydedilir.
2. **Sunucu bilgisayarına ya da `.env` dosyasına da ulaşılamıyorsa.** Veritabanı parolasını (`.env` içindeki
   `DB_PASSWORD` ve PostgreSQL `postgres` kullanıcısının parolası) bilen kişi veritabanı yöneticisi olarak
   müdahale eder. Bu teknik bir iştir; bir yazılım geliştiriciden yardım alın. Hiçbir veri kaybolmaz, en kötü
   durumda 10. bölümdeki yedekten geri dönülür.

Böyle bir durumda iş yavaşlamasın diye kurulumdan hemen sonra şunları yapın:

- [ ] En az **iki yönetici** hesabı açın (ikincisi için `python scripts/ilk_admin_olustur.py --ek-yonetici`) ve bunları
      **farklı kişilere** verin.
- [ ] `.env` içindeki `DB_PASSWORD` ile `postgres` parolasını **sunucu bilgisayarının dışında** güvenli bir yerde
      saklayın (kilitli çekmecede zarf ya da şifre yöneticisi). Parolaları kimseyle paylaşmayın.
- [ ] Kurtarma yolunu bilen **en az iki kişi** olsun (örneğin sistem sorumlusu ve müdür).
- [ ] Kurtarma aracını bir kez **deneme yönetici hesabıyla** deneyin; gerçek bir sorunda ilk kez çalıştırmayın.
- [ ] Yedeklerin bir kopyası sunucu bilgisayarının dışında dursun (10. bölüm).

Geçici parolayı vermeden önce her zaman kullanıcının kimliğini doğrulayın; parolayı telefonda ya da mesajla
değil, mümkünse yüz yüze iletin.

## 6A. Önerilen güvenlik adımı: sunucuyu kısıtlı veritabanı kullanıcısıyla çalıştırın

Şimdiye kadar sunucu veritabanına `postgres` (tam yetkili) kullanıcıyla bağlanıyordu. Sunucuda bir güvenlik açığı
çıksa, saldırgan veritabanının tamamını silebilir ya da değiştirebilirdi. Bu bölümde sunucu için **yalnızca veri okuyup
yazabilen** ayrı bir kullanıcı (`tkys_uygulama`) oluşturulur. Bu kullanıcı:

- tablo oluşturamaz, silemez, değiştiremez; süper kullanıcı değildir,
- denetim kayıtlarına yalnızca satır ekleyebilir (değiştiremez, silemez),
- ileride güncellemeyle eklenen yeni tablolara otomatik olarak okuma/yazma yetkisi alır.

Tablo oluşturma ve güncelleme işleri (`alembic upgrade head`, yedekten geri yükleme) tam yetkili kullanıcıyla yapılmaya
devam eder; onun bilgileri `.env` içinde ayrıca tutulur. Bu adım **zorunlu değildir**; yapılmazsa sistem eskisi gibi çalışır.
Ofis sunucusuna kurarken yapmanız önerilir.

**1. Şu anki tam yetkili kullanıcının bilgisini "şema kullanıcısı" olarak da yazın.** `.env` dosyasında `DB_USER` ve
`DB_PASSWORD` satırlarında yazan değerleri aşağıdaki iki satıra aynen kopyalayın (örnek):

    DB_MIGRATION_USER=postgres
    DB_MIGRATION_PASSWORD=BURAYA_POSTGRES_PAROLASI

**2. Önce önizleme çalıştırın** (hiçbir şeyi değiştirmez, ne yapacağını gösterir):

    python scripts/uygulama_kullanicisi_olustur.py

**3. Kullanıcıyı oluşturun:**

    python scripts/uygulama_kullanicisi_olustur.py --uygula

Araç kullanıcıyı oluşturur, yetkilerini ayarlar ve **gerçekten kısıtlı olduğunu kendisi doğrular**. Sonunda rastgele bir
parolayı ekrana **yalnızca bir kez** yazar; hemen kopyalayın.

**4. `.env` dosyasındaki `DB_USER` ve `DB_PASSWORD` satırlarını değiştirin:**

    DB_USER=tkys_uygulama
    DB_PASSWORD=ARACIN_GOSTERDIGI_YENI_PAROLA

`DB_MIGRATION_USER` ve `DB_MIGRATION_PASSWORD` satırları olduğu gibi kalmalıdır.

**5. Sunucuyu yeniden başlatın ve deneyin:**

    schtasks /End /TN TKYS_Sunucu
    schtasks /Run /TN TKYS_Sunucu

Tarayıcıda `http://SUNUCU_ADRESI:8000/api/saglik` açılmalı, uygulamadan giriş yapabilmelisiniz.

**Sonrasında bilmeniz gerekenler**

- **Güncelleme** (11. bölüm): `python -m alembic upgrade head` komutu `DB_MIGRATION_*` bilgisiyle kendiliğinden tam yetkiyle
  çalışır; yeni tablolar `tkys_uygulama` kullanıcısına otomatik yetkilendirilir.
- **Yedekleme** (10. bölüm) kısıtlı kullanıcıyla çalışır; yalnızca okur.
- **Yedekten geri yükleme** yeni veritabanı oluşturduğu için `DB_MIGRATION_*` bilgisi gerekir. Yoksa araç bunu açıkça söyler.
- Parolayı unutursanız ya da yenilemek isterseniz: `python scripts/uygulama_kullanicisi_olustur.py --uygula --parolayi-yenile`
  (yeni parolayı `.env` içindeki `DB_PASSWORD` satırına yazın).
- **`.env` dosyası artık tam yetkili parolayı da içerir.** Dosyaya yalnızca sunucuyu yöneten kişinin erişebildiğinden emin olun;
  GitHub'a asla göndermeyin (zaten `.gitignore` ile gizlidir).
- Eski haline dönmek için `.env` içinde `DB_USER` ve `DB_PASSWORD` satırlarını tekrar tam yetkili kullanıcınınkilerle değiştirmeniz yeter.

## 7. Sunucuyu ağa açın

Sunucu bilgisayarının adresini öğrenin:

    ipconfig

"IPv4 Address" satırındaki adresi (örn. `192.168.1.20`) not edin. Bu adresin değişmemesi için
modem/ağ yöneticisinden bu bilgisayara sabit (rezerve) adres verilmesini isteyin.

Sunucuyu tüm ağ arayüzlerinde başlatın (`--reload` canlıda kullanılmaz):

    uvicorn server.sunucu:app --host 0.0.0.0 --port 8000

Windows Güvenlik Duvarı'nda 8000 numaralı port için gelen bağlantıya izin verin
(yönetici PowerShell'de):

    New-NetFirewallRule -DisplayName "TKYS Sunucu" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private

Bu kural yalnızca "Özel" (Private) ağ profilinde geçerlidir. Ağınız "Genel" görünüyorsa
ağ yöneticinize danışın. **PostgreSQL portunu (5432) ağa açmayın;** istemciler veritabanına
doğrudan değil, yalnızca sunucu üzerinden bağlanır.

## 8. Sunucunun bilgisayar açılınca kendiliğinden başlaması

Her sabah elle terminal açıp `uvicorn` yazmamak için sunucu, Windows Görev Zamanlayıcı ile bilgisayar
açılınca kendiliğinden başlatılır. **Yönetici olarak açılmış PowerShell'de**, proje klasöründe,
sanal ortam etkinken:

    python scripts/windows/sunucu_kurulum.py

Bu komut `TKYS_Sunucu` adlı görevi oluşturur. Görev, bilgisayar açıldıktan 30 saniye sonra (kimse giriş
yapmasa da) `scripts/windows/sunucu_baslat.py` betiğini çalıştırır. Betik önce PostgreSQL'in hazır olmasını
bekler, sunucuyu başlatır ve sunucu beklenmedik şekilde kapanırsa 10 saniye sonra yeniden başlatır.

Betik görevin iki ayarını da düzenler: Windows'un `schtasks` ile kurulan görevlere varsayılan olarak koyduğu
**"3 günden uzun sürerse durdur"** sınırını kaldırır (sunucu sürekli çalışır, bu sınır kalırsa açılıştan yaklaşık 3 gün sonra
kapanırdı) ve görev kapanırsa 1 dakika arayla 3 kez yeniden başlatılmasını sağlar. Bu betik daha önce bu ayarlar olmadan
çalıştırıldıysa yeniden çalıştırmak yeterlidir; görev üzerine yazılır. Ayarı görmek için:

    (Get-ScheduledTask -TaskName TKYS_Sunucu).Settings | Select-Object ExecutionTimeLimit, RestartCount

`ExecutionTimeLimit` değeri `PT0S` (sınırsız) olmalıdır.

Hemen denemek için (bilgisayarı yeniden başlatmadan):

    schtasks /Run /TN TKYS_Sunucu

**HTTPS ve sertifika anahtarı:** Sunucu sertifikayla (HTTPS) çalışıyorsa kurulum `docs/deployment/TLS_Kurulum_Rehberi.md` içindedir. Özel anahtar dosyasının
(`sertifika\anahtar.pem`) şifresiz olduğunu unutmayın; koruması klasör iznidir. Yalnızca `Administrators` ve `SYSTEM` erişebilmelidir. Kontrol:

    icacls C:\TKYS\sertifika\anahtar.pem

Çıktıda `Users`, `Everyone` ya da `Authenticated Users` görünmemelidir. Görünürse `icacls C:\TKYS\sertifika\anahtar.pem /inheritance:r /grant:r "Administrators:F" "SYSTEM:F"` ile daraltın.

Sunucunun çalıştığını `http://SUNUCU_ADRESI:8000/api/saglik` adresini tarayıcıda açarak görebilirsiniz (`{"durum":"calisiyor"}` yazmalı).
Sunucunun çıktıları ve hataları `logs\sunucu.log` dosyasına yazılır (5 MB'ı aşınca yeni dosyaya geçilir).

**Kullanıcı "beklenmeyen hata" mesajı görürse:** ekranda yalnızca genel bir mesaj çıkar (iç ayrıntılar kullanıcıya gösterilmez). Gerçek neden
sunucuda `logs\sunucu.log` dosyasına, zamanıyla birlikte şu biçimde yazılır:

```
Sunucu hatası 500: POST /api/kullanicilar
Traceback (most recent call last): ...
KeyError: 'rol_id'            <- asıl neden burada
```

Satırın başındaki **yöntem ve adres** hangi işlemin bozulduğunu, altındaki izin son satırı nedenini gösterir. Bir hatayı geliştiriciye
iletirken bu bloğu olduğu gibi gönderin. Dosyada **veritabanı hata mesajları** yer alabilir (örn. yinelenen bir öğrenci numarası);
dosya yalnızca sunucuda tutulur, paylaşırken içeriğe göz atın. Kullanıcı hataları (404 bulunamadı, 403 yetkisiz, 409 çakışma, 422 geçersiz girdi) hata sayılmaz ve bu dosyaya yazılmaz.

Sorun çıkarsa:

- Görev çalışmıyorsa ya da sunucu açılmıyorsa önce `logs\sunucu.log` dosyasına bakın.
- Python yolu başka bir kullanıcıya aitse ve "SYSTEM" hesabı ona erişemiyorsa, görevi bunun yerine
  kullanıcı giriş yapınca başlatın: `python scripts/windows/sunucu_kurulum.py --oturum`
  (bu durumda bilgisayar açıldıktan sonra o kullanıcının giriş yapması gerekir).
- Görevi silmek için: `python scripts/windows/sunucu_kurulum.py --kaldir`

Sunucu kodunu güncelledikten sonra çalışan sunucunun yeni kodu alması için görevi yeniden başlatın:

    schtasks /End /TN TKYS_Sunucu
    schtasks /Run /TN TKYS_Sunucu

## 9. İstemci bilgisayarlarında

Her istemcide proje kurulu olmalı (3. adımdaki sanal ortam ve bağımlılıklar yeterli;
PostgreSQL gerekmez). Sunucu adresini verip uygulamayı açın:

    $env:TKYS_API_URL = "http://192.168.1.20:8000"
    python -m client.login_ekrani

Bağlanamazsa önce istemci bilgisayarın tarayıcısından `http://192.168.1.20:8000/api/saglik`
adresini açmayı deneyin. Açılmıyorsa sorun ağ/güvenlik duvarındadır, uygulamada değil.

## 10. Yedekleme

Yedekleme için `scripts/windows/README.md` dosyasındaki adımları uygulayın
(`python scripts/windows/kurulum.py` ile `TKYS_Otomatik_Yedekleme` görevi kurulur: her gün **05:00**; bilgisayar o saatte kapalıysa açıldığında yakalar.
Yedek kayıtları `logs\yedekleme.log`, dosyalar `backups\` (ya da `TKYS_BACKUP_DIR`) içindedir; yedek veritabanı adını `.env` içindeki `DB_NAME`'den alır.
Görevin son sonucu için: `schtasks /Query /TN TKYS_Otomatik_Yedekleme /V /FO LIST` ("Last Result: 0" başarılı demektir).
Özellikler: günlük otomatik yedek, 14 günlük rotasyon (en yeni 3 yedek her zaman korunur), geri yükleme doğrulaması).
Yedeklerin en az bir kopyasını sunucu bilgisayarının dışında (harici disk gibi) saklayın.

**Yedek klasörüne erişim (SEC-T13):** Yedek dosyaları parola özetlerini ve kişisel verileri (öğrenci ad soyad, telefon) içerir.
Yedek klasörüne (`backups/` ya da `TKYS_BACKUP_DIR`) ve harici diskteki kopyaya yalnızca sistem sorumlusu erişebilmelidir:
klasörü ağda paylaşmayın ve Windows'ta klasör izinlerinden (Özellikler → Güvenlik) "Users" / "Everyone" erişimini kaldırın,
yalnızca sistem sorumlusu hesabı ve SYSTEM kalsın. Uygulama kullanıcıları yedeklere API üzerinden erişemez; koruma bu klasör izniyle tamamlanır.

## 11. Güncelleme

Yeni sürüm geldiğinde sunucu bilgisayarında, sunucuyu durdurduktan sonra:

    git checkout develop
    git pull origin develop
    python -m pip install -r requirements.txt
    python scripts/backup/veritabani_yedekle.py
    python -m alembic upgrade head
    python scripts/sema_dogrula.py
    uvicorn server.sunucu:app --host 0.0.0.0 --port 8000

Migration'dan önce her zaman yedek alın. `sema_dogrula.py` çıktısında `ŞEMA UYUMLU` görmeden sunucuyu başlatmayın.

**Personel ve kullanıcı tablolarının birleşimi** (migration `b9d4f7a2c613`) için adım adım rehber: `docs/deployment/Personel_Kullanici_Gecis_Rehberi.md`.
Bu migration'ı **önce bir kopyada deneyin**, sonra gerçek veritabanına uygulayın.
Sunucu kodu değiştiğinde çalışan sunucu yeniden başlatılmalıdır.

**Geliştirme bilgisayarlarında da** (her `git pull origin develop` sonrası) aynı kontrol gerekir; çünkü yeni kod, henüz oluşturulmamış bir
tablo ya da sütun bekleyebilir ve uygulamada "Veritabanı şeması sunucu sürümüyle uyumlu değil" (503) hatası çıkar:

    python -m alembic heads              # tek satır göstermeli
    python -m alembic upgrade head
    python scripts/sema_dogrula.py       # son satır: ŞEMA UYUMLU

`alembic heads` **iki satır** gösteriyorsa (iki geliştirici aynı anda migration eklemiş) `upgrade` çalıştırmayın; ekibe bildirin, `develop`'ta
bu iki ucu birleştiren bir migration gerekir.

### Veritabanını sıfırdan, temiz kurmak (canlıya geçmeden önce test verilerini atmak)

Canlıya geçmeden önce test kayıtlarını **silmeden**, yeni ve boş bir veritabanı kurmak için (eskisi güvende kalır, gerekirse geri dönülür).
Sunucu bilgisayarında, yönetici PowerShell'de, `cd C:\TKYS` ve sanal ortam etkinken:

1. Sunucuyu durdurun: `schtasks /End /TN TKYS_Sunucu` (açık bağlantı kalmadığını `psql -U postgres -c "SELECT count(*) FROM pg_stat_activity WHERE datname='tkys';"` ile görün; sonuç 0 olmalı).
2. Yedek alın: `python scripts/backup/veritabani_yedekle.py`.
3. Eski veritabanını yeniden adlandırın: `psql -U postgres -c "ALTER DATABASE tkys RENAME TO tkys_eski_YYYYAAGG;"` (tarihli bir ad verin).
4. Yeni boş veritabanını aynı adla oluşturun: `psql -U postgres -c "CREATE DATABASE tkys;"` (`.env` içindeki `DB_NAME` değişmez, yedek görevi de aynı adı kullanmaya devam eder).
5. Tabloları kurun: `python -m alembic upgrade head`, ardından kısıtlı kullanıcıya yetki verin: `python scripts/uygulama_kullanicisi_olustur.py --uygula`
   (bu adım olmadan `sema_dogrula.py` "alembic_version tablosuna erişim engellendi" der; mevcut kullanıcının parolası değişmez).
6. Kontrol: `python scripts/sema_dogrula.py`: son satır `ŞEMA UYUMLU` olmalı.
7. İlk yönetici hesabını bölüm 6'daki gibi oluşturun, sunucuyu başlatın (`schtasks /Run /TN TKYS_Sunucu`) ve giriş yapıp geçici parolayı değiştirin.
8. Yeni veritabanından ilk yedeği alın ve geri yüklemeyi doğrulayın (`scripts/windows/README.md`, "Geri yükleme").

Eski veritabanını (`tkys_eski_...`) canlıya geçişin sorunsuz olduğunu görene kadar silmeyin.

### `alembic upgrade head` hata verirse: `column ... does not exist`

Örnek hata:

    psycopg2.errors.UndefinedColumn: column "psikolog_pasifligi_nedeniyle_pasif" of relation "danisan_kodlari" does not exist

**Anlamı:** `alembic current` veritabanını "güncel" gösteriyor ama eski bir migration'ın oluşturması gereken sütun ya da indeks gerçekte yok
(migration o bilgisayarda atlanmış ya da farklı bir sırayla işlenmiş). Yeni bir migration o sütunu kullanmaya çalışınca hata verir.
Hata olduğunda işlem geri alınır, **veri bozulmaz**. Temiz kurulumda (örn. CI) bu sorun çıkmaz; yalnızca daha önce kurulmuş bir veritabanında görülür.

**Yapılacaklar:**

1. Sunucuyu durdurun ve yedek alın: `python scripts/backup/veritabani_yedekle.py`
2. Neyin eksik olduğunu bulun (veritabanına yazmaz):

       python scripts/sema_dogrula.py --ayrinti

   Çıktıdaki **`EKSİK (olması gereken ama veritabanında yok)`** bölümü eksik tablo, sütun ve indeksleri tek tek listeler.
3. Eksik nesneleri bir geliştiriciyle birlikte tamamlayın: hata mesajındaki tablo adına göre `database/migrations/versions/` altındaki ilgili
   migration'daki komutu `IF NOT EXISTS` ile çalıştırmak yeterlidir (nesne zaten varsa hiçbir şey yapmaz, veri silmez).
4. `python -m alembic upgrade head` komutunu tekrar çalıştırın, ardından `python scripts/sema_dogrula.py` ile `ŞEMA UYUMLU` sonucunu görün.

**Randevu çakışma kuralları eksikse** (`sema_dogrula.py` çıktısında `randevular.oda_randevu_cakisma` ve `psikolog_randevu_cakisma`): bu kurallar aynı
psikoloğa ya da odaya aynı saatte iki randevu verilmesini veritabanı seviyesinde engeller. Eklemek için ayrı bir araç vardır; önce yedek alın:

    python scripts/randevu_cakisma_onar.py kontrol          # eksik kural ve çakışan randevu var mı? (yalnızca okur)
    python scripts/randevu_cakisma_onar.py uygula --dene    # dener, sonunda geri alır
    python scripts/randevu_cakisma_onar.py uygula           # uygular

Çakışan randevu varsa kural eklenemez; araç çakışmaları listeler ve hiçbir şey değiştirmez (önce arayüzden birini iptal edin ya da saatini değiştirin).

**Yapmayın:** `python -m alembic stamp ...` ile sürümü zorla "güncel" işaretlemeyin. `stamp` yalnızca sürüm numarasını değiştirir, eksik nesneleri
oluşturmaz; sorunu çözmez, aksine gizler ve bu hatanın asıl nedeni olur.

### Veritabanı şeması kontrolü (`sema_dogrula.py`)

Kod yeni bir tablo ya da sütun beklediği hâlde veritabanında yoksa (migration çalıştırılmamış ya da atlanmış), kullanıcılar
ekranda **"Veritabanı şeması sunucu sürümüyle uyumlu değil... python -m alembic upgrade head"** uyarısını görür
(sunucu bu durumda 503 döner; hangi sütunun eksik olduğu `logs\sunucu.log` dosyasına yazılır).

Kontrol aracı canlı veritabanına hiçbir şey yazmaz. Aynı PostgreSQL sunucusunda geçici bir veritabanı oluşturup migration'ları
baştan çalıştırır, canlı veritabanını onunla karşılaştırır, geçici veritabanını siler (yaklaşık 10-30 saniye):

    python scripts/sema_dogrula.py              # özet
    python scripts/sema_dogrula.py --ayrinti    # varsayılan değer / kural tanımı gibi ayrıntıları da listeler

Veritabanı oluşturabilmesi için `.env` içinde tam yetkili kullanıcı gerekir (`DB_MIGRATION_USER` / `DB_MIGRATION_PASSWORD`;
bunlar yoksa `DB_USER` / `DB_PASSWORD` kullanılır). Sonuçlar:

| Son satır | Anlamı | Yapılacak |
|---|---|---|
| `ŞEMA UYUMLU` | Her şey yolunda | Bir şey yapmayın |
| `ŞEMA ESKİ` | Alembic sürümü geride | `python -m alembic upgrade head`, sonra aracı tekrar çalıştırın |
| `TUTARSIZ ŞEMA` | Sürüm güncel görünüyor ama bazı tablo/sütunlar eksik (bir migration atlanmış ya da tablolar elle değiştirilmiş) | `alembic upgrade head` bunu **düzeltmez**; yedek alın, `--ayrinti` çıktısındaki `EKSİK` listesini bir geliştiriciye gösterin (yukarıdaki `column ... does not exist` bölümüne bakın) |

`FAZLA` olarak listelenen nesneler (eski sürümlerden kalan sütun gibi) genellikle zararsızdır, kontrolü başarısız saymaz.

## Bilinen sınırlar

- Sunucu şu an bağlantıları şifresiz HTTP ile alır. Yalnızca güvendiğiniz kapalı yerel ağda
  kullanın; internete açmayın.
