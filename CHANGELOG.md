# Değişiklik Günlüğü (CHANGELOG)

Bu dosya TKYS'nin sürümler arasındaki önemli değişikliklerini listeler. Ayrıntılar ilgili Pull Request'lerdedir (GitHub, `develop` dalı).
Biçim: [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/). Sürüm numaraları [Anlamsal Sürümleme](https://semver.org/lang/tr/) kuralına uyar.

## [1.0.0] — Yayın tarihi: GO/NO-GO kararından sonra yazılacak

İlk kararlı sürüm. 21 Eylül – 24 Kasım 2026 arasında, 8 haftalık yol haritasıyla geliştirildi (yaklaşık 500 Pull Request).
Mimari: PySide6 masaüstü istemci → REST (FastAPI) → PostgreSQL. Veritabanı şeması Alembic migration'larıyla yönetilir.

### Kimlik doğrulama ve oturum

- Öğrenci & Faaliyet Raporları sayfasında sekmelerin üstündeki boydan boya ince gri çizgi kaldırıldı.
- Ekran incelemesi düzeltmeleri (bütün roller ve sayfalar tek tek açılıp bakıldı):
  - Zil: uzun bildirim satırları sağdan kesiliyordu (ör. "Bakım (5 gün gecikt"); artık alt satıra geçer (en fazla 3 satır), sondaki → hep görünür, tam metin ipucunda da durur. Kişisel satır düzgün cümle oldu: "Randevunuz: yarın 1" yerine "Yarın 1 randevunuz var" (cihaz rezervasyonu da aynı).
  - Yetki Raporu (ve Yönetim Raporları › Yetkiler, grafik, Excel): roller kod olarak değil Türkçe adıyla görünür ("DANISMA_OGRENCISI" yerine "Danışma Öğrencisi"). `/api/yetki-raporu` yanıtına `gorunen_ad` eklendi; eski sunucuyla istemci kodu göstermeye devam eder.
  - Yeni Oda Ekle ve Yeni Randevu pencerelerinin başlığındaki iç kodlar ("ROOM-001", "APT-002") kaldırıldı.
  - Bakım ve Kalibrasyon sayfasında sekmelerin altındaki boydan boya ince gri çizgi kaldırıldı.
  - Bakım kaydında maliyet kutusuna anlaşılmayan bir şey yazılınca (ör. "bin lira") kayıt sessizce 0 TL ile yapılıyordu; artık uyarı çıkar ve kayıt yapılmaz. "1.250,50", "1250", "1 250 TL" gibi yazımlar anlaşılır; boş bırakılırsa 0 TL. Veritabanı değişmedi; migration gerekmez.
- Kaydedilmemiş değişiklik uyarısı: formlarda bir alana yazıp ya da seçim yapıp Vazgeç, Esc veya pencereyi kapatma (X) ile çıkılırsa "Yaptığınız değişiklikler kaydedilmedi" sorusu çıkar ("Düzenlemeye Dön" / "Değişiklikleri At ve Kapat"). Kaydet sormaz; hiçbir şey değişmediyse de sormaz. Küçük onay/seçim pencereleri (iptal nedeni, parola talebi, rol seçimi, oda seçimi) etkilenmez. Oturum sona erince açık formlar soru sorulmadan kapanır.
- Kaydedilmemiş değişiklik uyarısı tamamlandı: Yeni Randevu, Randevu Düzenle ve oda ekleme/düzenleme formları da artık sorar (önceden yazılanlar sormadan kayboluyordu); tarihi açılır takvimden seçmek de değişiklik sayılır. Oturum sona erince açık kalan Randevu Düzenle penceresi de kapanır.
- Hata düzeltmesi: Rol Oluştur penceresinde oturum sona ermişken Kaydet'e basılınca "Beklenmeyen hata" çıkıyordu; pencere artık normal biçimde kapanır ve giriş ekranına dönülür.
- Menü sadeleşti: Öğrenci & Faaliyet grubundaki dört rapor (Puan, Öğrenci, Faaliyet, Danışma Masası) tek "Öğrenci & Faaliyet Raporları" sayfasında dört sekme oldu. Rapor ekranları ve çıktıları aynı; her rol yalnızca izni olan sekmeleri görür (öğrenci/faaliyet/puan: "Öğrenci ve faaliyet raporlarını görüntüleme", Danışma Masası: "Danışma masası raporlarını görüntüleme"). Sunucu ve veritabanı değişmedi.
- Kullanıcı & Personel: "Aktiflik Düzenle" düğmesi "Kullanıcı Düzenle" oldu. Açılan pencerede yanlış yazılan kullanıcı adı düzeltilebilir ve hesap aktif/pasif yapılabilir. Ad kuralları ve benzersizlik hesap oluşturmadaki gibidir; parola, rol ve geçmiş kayıtlar değişmez. Kendi hesap, ADMIN ve üst roldeki hesap değiştirilemez; değişiklik denetim kaydına yazılır (adlar kişisel veri olduğu için kayda yazılmaz). Yeni uç: `PATCH /api/kullanicilar/{id}/kullanici-adi`.
- "Hesabı Sil" düğmesi menüde en sağa alındı. Sunucu bu işlemi bilmiyorsa (sunucu güncel değilse) artık yanlışlıkla "hesap zaten silinmiş" denmez; sunucunun güncellenmesi gerektiği söylenir.
- Bakım ve Kalibrasyon tek sayfada: menüdeki **Bakım Planları**, **Bakım Kayıtları** ve **Kalibrasyon** sayfaları birleşti; yeni sayfanın üç sekmesi var: **Yapılacaklar** (planlar; en acil iş en üstte, pasif planlar en altta), **Bakım Geçmişi** ve **Kalibrasyon Geçmişi**. Sekmeler kullanıcının iznine göre görünür; sağ üstteki ekleme düğmesi açık sekmeye göre değişir. Zil, Ana Kontrol Paneli ve Cihaz Uygunluğu'ndaki bağlantılar ilgili sekmeyi açar. Plan satırındaki ▶ düğmesi **✔ Yapıldı** oldu (bakım/kalibrasyon kaydı formunu planla dolu açar, kaydedince plan ilerler). Geçmiş listelerinde sonraki bakım / geçerlilik tarihi yalnızca cihazın en son kaydında izlenir; aynı cihazın eski kayıtlarında "Yenisi yapıldı" yazar ve bunlar yaklaşan/gecikmiş sayılmaz (Ana Kontrol Paneli'ndeki bildirim kuralıyla aynı). Ayrı **Bildirim** sütunu kaldırıldı; hatırlatma süresi rozetin ipucunda görünür (Excel aktarımında da Bildirim sütunu yok). Sunucu ve veritabanı değişmedi; migration gerekmez.
- Kopyalama: tablolarda Ctrl+C seçili satırı (Excel'e yapışacak biçimde) kopyalar; tabloda sağ tık menüsünden "Hücreyi Kopyala" / "Satırı Kopyala" kullanılır. Ekrandaki düz yazılar (etiketler, ayrıntı alanları) fareyle seçilip kopyalanabilir; düğme, tıklanabilir kart ve bağlantı gibi tıklanınca bir şey yapan alanlar değişmez.
- Kullanıcı & Personel ekranına "Hesabı Sil" düğmesi eklendi: yalnızca pasif ve hiçbir geçmiş kaydı (randevu, rezervasyon, danışan, duyuru, denetim vb.) olmayan hesap kalıcı silinir; kaydı olan hesap için "pasife alın" uyarısı çıkar. Danışma Öğrencisi hesabının kayıtsız öğrenci kaydı da birlikte silinir. ADMIN, aktif ve kendi hesabı silinemez; silme denetim kaydına yazılır (kullanıcı adı ve parola özeti yazılmaz).
- Hata düzeltmesi: Faaliyet Birimleri ekranında "KISI" görünüyordu; birim adları artık Türkçe karakterle yazılır ve gösterilir ("KİŞİ", "GÜN", "DAKİKA"). Mevcut birimler yükseltmeyle düzeltilir (`c8d2f4a6b913`).
- Hata düzeltmesi: Kullanıcı / Personel ekranında pasife alınan Danışma Öğrencisi, Öğrenciler ekranında ve öğrenci raporunda hâlâ "aktif" görünüyordu. Hesabın durumu değişince bağlı öğrenci kaydı da değişir (açık görevi olan öğrenci pasife alınamaz).
- Tablolarda kısalan metne tıklayınca açılan tam metin kartı kaldırıldı; tam metin yalnızca üzerine gelince ipucu olarak görünür (tüm tablolar).
- Tablolarda sığmayıp "…" ile kısalan metnin üzerinde fareyi bekletince tam metin ipucu olarak görünür (tüm tablolar; Oda Yönetimi, Cihaz Envanteri vb.). Metin sığıyorsa bir şey değişmez.
- Hata düzeltmesi: tabloda kısalan metni gösteren tam metin kartı, açılır kutuların içindeki listeye de tablo gibi davranıp "Beklenmeyen hata" penceresi açabiliyordu (örn. Kullanıcı Oluştur'da rol listesi); kart artık yalnızca tablolarda çalışır.
- Kullanıcı adında kelimeler arasına tek boşluk konabilir (`Fatma BAYRAM`). Başta/sonda boşluk, art arda boşluk ve görünmez/geniş boşluk karakterleri yine reddedilir; `Fatma BAYRAM` ile `Fatma_BAYRAM` ayrı hesaplardır, büyük/küçük harf ve Türkçe harf farkı eskisi gibi gözetilmez. Mevcut kullanıcı adları değişmez; veritabanı migration'ı gerekmez.
- Faaliyet Kayıtları'ndaki "Faaliyet Sil" düğmesi diğer sayfalardaki silme/iptal düğmeleriyle aynı koyu gri-lacivert stile alındı (düğmeye özel kırmızı stil kaldırıldı).
- Test düzeltmesi: PostgreSQL parola testlerinde rastgele kısa kod (hex) bazen hiç rakam içermediği için parola politikası (en az bir rakam) testi çok nadiren kırıyordu; test parolalarına sabit bir rakam eklendi.
- Test düzeltmesi: `test_yas_terapi_gorusme.py` sabit randevu tarihi (7 Aralık 2026) geçmişte kalınca başarısız oluyordu; tarihler artık "şimdi"ye göre (ilk iş günü 10:00) üretilir. Tüm testler tarandı: sabit `2027-01-05` ile çalışan iki cihaz rezervasyonu test dosyası (oda çakışması, bölüm/proje türü) da aynı şekilde "şimdi"ye göre düzeltildi (5 Ocak 2027'de kırılacaktı).
- Oturum süresi dolduğunda (veya hesap başka yerden çıkış yapınca) Ana Sayfa artık çökmez: istemci "Oturum sona erdi" akışına yönlenir ve giriş ekranına döner.
- Yukarı/Aşağı ok tuşları her sayfada çalışır: tabloya tıklayınca ↑/↓ seçili satırı bir önceki/sonraki satıra taşır (ilk/son satırda durur, satır görünür kalır); satır seçilemeyen tablolarda ve kaydırma çubuğu olan sayfalarda alanı yukarı/aşağı kaydırır. Açılır liste, sayı/tarih kutusu ve çok satırlı metin kutusu kendi ok davranışını korur; tabloya tıklayınca daha önce odaktaki açılır liste ok tuşunu kapmaz.
- Sunucu yanıtları gzip ile sıkıştırılır (1 KB üstü): büyük listeler ağda 10-40 kat küçülür (rezervasyonlar 1366 KB → 33 KB, randevular 582 KB → 21 KB); Wi-Fi'daki istemcilerde ekran açılışı hızlanır, istemci gzip'i kendiliğinden açar. Sorun çıkarsa `.env` içinde `TKYS_YANIT_SIKISTIRMA=0` yazılıp sunucu yeniden başlatılır (kod değişikliği gerekmez).
- Yeni araç `scripts/canli_performans_olcumu.py`: canlı sunucuya salt okunur (yalnızca GET) performans ölçümü; tek tek uç süreleri, ağdan geçen boyut ve sıkıştırma durumu ile N eşzamanlı kullanıcıda gecikme (medyan, %95, %99) ve hata sayısını raporlar, kanıt dosyası yazar (parola/token içermez). Canlı doğrulama listesi §6'ya eklendi.
- Arayüz tutarlılığı: menü ve sayfa adı tek ("Denetim Kayıtları"); Öğrenciler'de "Aktiflik Düzenle" ve "Detay / Puanlar" satır seçilmeden pasif (üzerine gelince nedenini söyler), grup süzgeci "Tüm Gruplar", Pasif Öğrenci kartı alarm kırmızısı yerine nötr gri; Oda Etkinlikleri düğmeleri pasifken ipucu verir; Denetim'deki işlem seçicinin oku diğer açılır kutularla aynı; Danışma Masası Raporları ve Danışma Masası Yönetimi diğer liste sayfalarıyla aynı görünüme getirildi (başlık, renk şeritli kartlar, soldan hizalı tablo başlıkları, renkli durum rozetleri, düğmeler başlıkta); kısa ekranda (768 piksel monitör, Mac pencereleri) satırlar daralır ve boşluklar azalır, liste yaklaşık 6 yerine 8 satır gösterir; Yönetim listesinde tarihler saniyesiz yazılır. "Yeni Görev Ekle" düğmesi ve penceresi "Görev Kaydı Ekle" oldu (sayfadaki "görev kaydı" diliyle aynı). Danışma Masası Raporları'nda "Seçilen dönem: ..." satırı kısa ekranda da görünür. "Rolü Pasife Al" onayı diğer onay pencereleriyle aynı görünümde ("Rolü pasife al" / "Vazgeç"; Enter varsayılan olarak Vazgeç'e basar).
- Rol & İzin Yönetimi: ⓘ penceresi yeni stilli bilgi kutusuna taşındı (kalın izin adı, metin, tek "Tamam" düğmesi); tek başına çalışan izinlerin notu maddelendi ("Şu sayfaların görünmesi için de başka izinlerle birlikte verilmelidir:"); kapalı rol kutularında tekrar eden uzun parantez "(geçerli değil)" olarak kısaltıldı, neden ipucunda ve üstteki notta.
- Yalnızca belirli role anlamlı izinler (Danışma Oturumu Yönet: yalnız Danışma Öğrencisi) artık başka rollere verilemez: İzin Düzenle'de diğer roller kapalı ve gerekçeli gelir, eski yanlış atama Kaydet'e basınca kalkar; matriste bu atamalar turuncu ⚠ ile işaretlenir ve üstteki bantta listelenir. Danışma Oturumu Yönet için açıklama notu eklendi.
- Rol & İzin Yönetimi'ndeki ⓘ açıklamaları sadeleştirildi: önce izin ne açıyor (tek cümle), sonra madde madde "Birlikte verilmesi gerekenler" ve her birinin nedeni (sayfanın görünmesi için / pencere listeyi yüklediği için). Matris renkleri yumuşatıldı; bağımsız izinler nötr beyaz-gri satırlarla gruplardan net ayrılır.
- Rol & İzin Yönetimi matrisinde birbirine bağlı izinler yan yana listelenir ve aynı renkli nokta ile çok açık aynı renk zeminle işaretlenir (Randevu/Oda, Cihaz, Kullanıcı, Rol & İzin, Faaliyet/Öğrenci gibi gruplar; temel izin önce, ona bağlı olanlar altında). Hiçbir izne bağlı olmayanlar renksiz ve en altta durur. Noktanın ipucu, birlikte çalışan izinleri listeler.
- Rol & İzin Yönetimi'ndeki onay pencereleri (bağlı izinleri ver / bağlı izinlerle birlikte kaldır / eksik izinleri tamamla) ortak, düzenli bir kutuya taşındı: düğmeler eşit boyda ve aralıklı, onay düğmesi işlemi söylüyor ("Bağlı izinleri de ver") ve mavi, Vazgeç nötr; metin seçilip boyanmıyor; Esc ve varsayılan düğme güvenli (Vazgeç).
- Rol & İzin Yönetimi: menüde hiç geçmeyen izinlerin bağları da tanımlandı: 'Öğrenci kaydını kalıcı silme' → 'Faaliyet kayıtlarını düzenleme' (Öğrenciler sayfası), 'Oda etkinliklerini yönetme' → 'Oda etkinliklerini görüntüleme'; yeni bir izin menüde geçmiyorsa bağının açıkça tanımlanması testle zorunlu.
- Rol & İzin Yönetimi: 'Cihaz envanterini yönetme' verilirken artık 'Cihaz uygunluğunu görüntüleme' de önerilir (Cihaz Envanteri sayfası ikisini ister); izin kaldırılırken etkilenen izinler zincirleme hesaplanır ve bağlı izinlerle birlikte kaldırma onayı istenir (Bağlı izinlerle birlikte kaldır / Vazgeç; izni rolde yarım bırakan seçenek yoktur). Tüm izinler tek tek ekleme ve kaldırma tutarlılığı için testle taranır.
- Rol & İzin Yönetimi'nde bağlı izinler otomatik tamamlanır: bir izin verilirken rolde çalışması için gereken başka izinler eksikse sistem onay sorar ve birlikte verir (Hayır denirse hiçbir şey kaydedilmez); eksik izinli roller sayfanın üstünde uyarılır ve tek tuşla tamamlanır. Oda Yönetimi sayfası oda listesi izni olmadan boş açılmaz.
- Randevu Yönetimi'nde Yeni Randevu ve Randevu Düzenle düğmeleri, oda listesi izni (Oda kullanım durumunu görüntüleme) olmayan özel rollerde gizlenir; Rol & İzin Yönetimi notu bu bağı yazar (pencerede "yetki yok, bilgiler yüklenemedi" uyarısı çıkmaz).
- Özel rollerde sayfa açılırken yüklenen verilerin izinleri (ör. Danışanlar için takvim ve oda listesi, Cihaz Envanteri için cihaz listesi; cihaz kayıt sayfalarında yeni kayıt düğmesi için cihaz listesi) sayfanın veya düğmenin görünürlüğüne ve Rol & İzin Yönetimi notlarına bağlandı; eksikse sayfa yarım çalışmak yerine menüde görünmez.
- Kullanıcı adı ve parolayla giriş; parolalar bcrypt ile saklanır. Kullanıcı adı büyük/küçük harf ve Türkçe harf duyarsız (`Yardımcı` = `yardimci`); 12 Türkçe harf kullanılabilir, taklit harfler (Kiril, Yunan) reddedilir.
- JWT tabanlı oturum (varsayılan 45 dakika); süresi dolan ya da geçersiz oturumda istemci giriş ekranına döner.
- Çıkışta oturum anahtarı iptal edilir; parola değişince ya da sıfırlanınca eski oturumlar geçersiz olur.
- İlk girişte ve geçici parolayla girişte zorunlu şifre değiştirme; parola politikası ve canlı kural listesi.
- Hesap kilidi (5 hatada 1 dk, 10 hatada 15 dk) ve istemci (IP) bazlı deneme sınırı; şifre değiştirmede de aynı sınır.
- "Şifremi unuttum": giriş ekranından parola sıfırlama talebi; yönetici bildirimden görüp geçici parola (48 saat geçerli) verir.
- Yönetici parolası uygulamadan sıfırlanamaz; sunucudaki kurtarma aracıyla ve ek yönetici oluşturma seçeneğiyle yönetilir.

### Yetkilendirme (RBAC)

- Roller: Yönetici (ADMIN), Müdür, Memur, Psikolog, Danışma Öğrencisi, Proje Asistanı; özel rol eklenebilir.
- İzin tabanlı erişim: her API ucu bir izinle korunur; menüler sunucudan gelen yetkilere göre oluşur ve oturum açıkken yenilenir.
- Rol & İzin Yönetimi ekranı: rol oluşturma/düzenleme/pasife alma, izin matrisi, izin ön koşulu uyarıları.
- Rol hiyerarşisi: kullanıcı kendi seviyesindeki ya da üstündeki rolü yönetemez (kullanıcı ve personel işlemlerinde).
- **Rapor izinleri ayrıldı (migration `a4c8e2f61d93`):** raporlar artık operasyon izinlerinden ayrı "Rapor: ..." izinleriyle açılır. Önceden Randevu Raporu
  "Takvim Görüntüle" izniyle herkese açıktı; Danışma Öğrencisi ve Proje Asistanı tüm psikologların ayrıntılı randevu raporunu (danışan kodu, yaş grubu, terapi türü,
  iptal nedeni) görüp Excel'e aktarabiliyordu. Yeni varsayılanlar: **Rapor: Tüm Randevular** Memur, Müdür, Admin; **Rapor: Kendi Randevuları** Psikolog, Admin
  (yalnızca kendi randevuları); **Rapor: Öğrenci ve Faaliyet** (Puan/Öğrenci/Faaliyet raporları) ve **Rapor: Cihaz** bugünkü erişimi korur. Kapsam rol adına değil
  izne bağlıdır: yeni açılan rol izin verilmedikçe hiçbir raporu görmez. Takvim ve randevu ekranları değişmedi (Danışma Öğrencisi randevu vermeye devam eder).
- **Rol & İzin matrisi: rapor izinleri bir arada (migration `b7e3a1c5d842`):** bağımsız rapor izinleri (Kendi/Tüm Randevular, Öğrenci ve Faaliyet, Danışma Masası, Yönetim) listenin sonunda tek blokta durur; *Danışma Oturumu Görüntüle* izni "Rapor: Danışma Masası" adını aldı. **Cihaz raporları artık Cihaz uygunluğu iznine bağlı değil:** rapor ekranlarının cihaz süzgeci listesi yeni `GET /api/cihaz-raporlari/cihazlar` ucundan ("Rapor: Cihaz" izniyle) yüklenir; Rapor: Cihaz diğer rapor izinleriyle aynı blokta durur. Yetkiler değişmedi.
- **Rol adları tekil:** sistem rolleriyle ya da birbiriyle aynı adda rol açılamaz; büyük/küçük harf, Türkçe harf (ı/i, ü/u, ş/s…), alt çizgi ve fazla boşluk farkı
  ayrı ad sayılmaz (önceden "Müdür", "Proje Asistanı", "Danışma Öğrencisi" adlarıyla ikinci bir rol, "İdari" ile "idari" iki ayrı rol açılabiliyordu). Rol Düzenle'de ad
  boşluklarla boşaltılamaz ve başka rolün adı verilemez (sunucu da denetler). Kullanıcı Oluştur / Rol Ata listesinde yalnızca işlemi yapanın atayabileceği roller görünür
  (ör. Müdür listede "Müdür" rolünü görmez; önceden seçince kaydederken reddediliyordu).

### Kullanıcı ve personel

- Kullanıcı ve personel kaydı tek işlemde, tek tabloda; personel kodu role göre otomatik üretilir.
- Kullanıcı pasifleştirme/aktifleştirme, rol değiştirme (psikolog için oda ve danışan kuralları), parola sıfırlama.

### Randevu

- Randevu oluşturma, düzenleme, iptal (nedeniyle); Tamamlandı / Gelmedi durumları.
- Psikolog ve oda çakışması veritabanı düzeyinde engellenir; formda dolu saatler soluk ve seçilemez.
- **İptal dışındaki her randevu saati doldurur:** Planlandı, Tamamlandı ve Gelmedi randevunun saati saat seçicide "Dolu" görünür ve aynı saate yeni randevu verilemez; yalnızca iptal saati boşaltır (oda çakışma denetimiyle aynı kural).
- Saat kuralı (saat başı 09:00–15:00, her randevu 1 saat; ekranla sunucu aynı kuralı uygular), hafta sonu ve geçmiş tarih kuralları; psikolog yalnızca kendi randevularını yönetir.
- Danışan kodları (yıl bazlı), danışan yaş grubu, terapi türü ve görüşme tipi; Danışanlar sayfası.
- Randevu Raporları sayfası ve dört sayfalı Excel çıktısı.

### Oda ve oda etkinlikleri

- Oda yönetimi; psikolog oda yetkileri (her psikologun en az bir odası).
- Oda Kullanımı: gün/hafta görünümü, randevu, cihaz rezervasyonu ve etkinlik blokları, mesai doluluk oranı.
- Oda Etkinlikleri: tek ya da çok günlü etkinlikler, çakışma denetimi, katılımcı sayısı (bilgi amaçlıdır; oda kapasitesiyle karşılaştırılmaz).
  Proje Asistanı da etkinlikleri görüntüleyip ekleyebilir, düzenleyebilir ve iptal edebilir (varsayılan izin; migration `a7c3e5b9d014`, yükseltmede otomatik gelir).

### Cihaz yaşam döngüsü

- Cihaz envanteri (envanter kodu, durum, oda), cihaz geçmişi zaman çizgisi.
- Cihaz rezervasyonu: çakışma, mesai ve sahiplik kuralları; düzenleme ve iptal; arızalı/bakımdaki cihaz rezerve edilemez.
- Cihaz Uygunluğu: haftalık takvim, gün detayı, müsait cihaz bulma.
- Bakım ve kalibrasyon kayıtları ve planları (periyot, uyarı süresi, geciken plan bildirimleri).
- Arıza bildirimi, çözüm notu ve yeniden açma. Cihazın **Arızalı** durumu tek kaynaktan, çözülmemiş arıza kaydından türetilir (elle seçilemez;
  Envanter, Uygunluk, Rezervasyon ve panel aynı sonucu gösterir). Mevcut tutarsız kayıtlar bir migration ile düzeltilir (aşağıdaki yükseltme notuna bakın).
- Bakım Planları'nda **▶** ile plandan tek tıkla bakım/kalibrasyon kaydı açma (cihaz ve plan seçili gelir, kayıt eklenince plan ilerler);
  Arıza Kayıtları'nda **◷** ile arızanın cihazının geçmişine geçiş.
- Bakım, Kalibrasyon, Arıza ve Rezervasyon listeleri en yeni 300 kayıtla açılır; **＋ 300 kayıt daha yükle** ile en çok 5000 kayda kadar uzatılır
  (5000 kayıtlı denemede ekran açılışı 12–99 saniyeden 1 saniyenin altına indi). Arama yüklü kayıtlarda çalışır.
- Ana panelde **bugünkü cihaz rezervasyonları** cihazı yönetenlere ve rezervasyon yapanlara gösterilir (memur, müdür, proje asistanı). Yalnızca Cihaz
  Uygunluğu'nu görebilen roller (örn. psikolog) için bu bölüm gösterilmez; randevu listesi tam genişlikte görünür.
- Cihaz listelerinde (rezervasyon, bakım, kalibrasyon, arıza, rapor ve ana panel) **seçili satırda cihaz adı okunuyordu**: açık mavi zeminde beyaz yazı çiziliyordu;
  artık koyu yazı kullanılır.
- Ana panelde **bugünkü oda etkinlikleri** (saat, ad, oda, katılımcı sayısı) giriş yapmış herkese gösterilir (salt okunur); iptal edilenler listelenmez,
  organize eden adı verilmez.
- Ana panel: **Bugün | Yarın | Bu hafta** seçici (randevu, rezervasyon, etkinlik); **Benim Günüm** (kişinin kendi bugünkü/yarınki randevu ve cihaz
  rezervasyonları); **Duyurular** (herkes okur; yayınlama/kaldırma yeni `DUYURU_YONET` izniyle, varsayılan Danışma Öğrencisi dışında herkes (migration `e5b9c1d7f302`); denetim kaydı tutulur). Duyuru **Okudum** düğmesiyle kullanıcı başına gizlenir (silinmez, diğerlerinde kalır; **Okunan duyurular** bölümünden geri getirilir); zilde yalnızca okunmamışlar görünür ve zilden de okundu işaretlenebilir (migration `f6c2d8a4b715`).
  Duyurular ve Benim Günüm kutuları boş olsa da görünür (boşken kısa bir açıklama yazar; sunucudan alınamazsa "yüklenemedi" yazar).
- Ana panel **Benim Günüm**: yetkiye göre "Bekleyen işlerim" satırları (devam eden danışma masası görevi, onay bekleyen danışma masası oturumları, açık cihaz arızaları); bekleyen yoksa görünmez.
  🔔 zil artık her rolde kişisel günlük bilgi ve okunmamış duyuruları da gösterir.
- Rezervasyon listesinde Rezerve eden sütunu ve satırda düzenle/iptal düğmeleri; arıza tarihleri gün.ay.yıl biçiminde; Raporlar'da
  "Tümü" döneminde tarih kutuları pasif. Bakım, Uygunluk, Rezervasyon ve Raporlar ekranları 1366 px'lik dizüstü ekranlarına sığar.
- Cihaz raporları (rezervasyon, geciken bakım planı) ve Excel aktarımı.
- **Dışa aktarma:** tüm rapor ve liste sayfalarında **⬇ Dışa Aktar** düğmesi; önce "Hangi türde kaydetmek istersiniz?" sorulur (Excel .xlsx ya da PDF), sonra
  dosya yeri seçilir. PDF: A4 yatay, sayfa numaralı, her sayfada tablo başlığı; tablo sayfası başına ilk 3000 satır (uzun listeler için Excel). Liste aktarımları
  denetim kaydına dosya türüyle (Excel/PDF) yazılır.
- **Rapor çıktıları:** özet satırlarında sayılar birimiyle görünür ("13 cihaz", "18 kayıt", "14.101,50 ₺", "6,1 gün", "97,33 saat"); hücre yine sayıdır (Excel'de toplanabilir).
  Liste boşken "Yok" tekrarı yazılmaz; PDF yüksek çözünürlükte (eşit harf aralığı), başlık şeritli, bölüm başlığı altındaki içerikle birlikte ve satırlar sayfa sonunda
  bölünmeden yerleşir, tablo başlığı her sayfada tekrarlanır. Excel dosyaları A4 yatay, sayfaya sığdırılmış, altbilgide sayfa numarasıyla yazdırılır.
- **🔔 Zil bildirimleri:** süresi dolan öğrenci kayıtları, sonucu girilmemiş randevular ve yedek uyarısı.
- Oda Yönetimi: **yalnızca pasif ve hiç kullanılmamış** odayı (randevu, cihaz rezervasyonu ya da etkinlik kaydı olmayan) uyarıyla veritabanından kalıcı silme.
  Aktif oda silinemez: önce pasife alınır; "Odayı Sil" düğmesi yalnızca pasif oda seçiliyken etkindir (sunucu da aynı kuralı uygular).

### Öğrenci, faaliyet ve danışma masası

- Öğrenci yönetimi (gönüllü, asistan, danışma masası), aktiflik, on yıllık kayıt silme ve erteleme.
- **Yeni Öğrenci Ekle penceresi yenilendi:** telefon alanı ipucu ile örneği çelişiyordu ("başına 0 yazmadan" derken örnek 0 ile başlıyordu); artık "Kullanıcı & Personel"
  ekranıyla aynı biçimde (+90, `(555) 123 45 67`) yazdıkça biçimlenir, başa yazılan 0 yok sayılır, eksik hane kırmızı ipucuyla gösterilir. Alan adları üstte, iki sütunlu düzen,
  öğrenci numarası yalnız rakam; okunaklı açık tema (koyu Windows temasında bozulmaz); Danışma Masası uyarısı sakinleştirildi (emoji ve turuncu düğme kalktı); Enter yanlışlıkla kaydetmez.
- Faaliyet türleri ve birimleri; faaliyet kayıtları; puan raporu ve Excel aktarımı.
- Danışma masası: öğrencinin görev başlatma/bitirme, yönetici onayı, elle görev ekleme/düzenleme (en fazla 10 saat),
  uzun görev uyarısı, onay bildirimleri, raporlar ve Excel aktarımı.

### Panel, bildirimler ve raporlar

- **Rapor yazıları sadeleştirildi** (tüm raporlama sayfaları, Excel ve PDF çıktıları): "süzgeç", "… bazlı", "rapora dahil edildi", "kırpılmış", "KVKK takibi" gibi ağır
  sözler kaldırıldı ("Listedeki öğrenci sayısı", "Psikologlara Göre", "yer alıyor", "Süresi dolan…"); uzun açıklamalar kısaltıldı. Yeni bir test, bu sözlerin raporlara geri
  dönmesini ve özet açıklamalarının 130 karakteri aşmasını engeller.
- **Yeni Duyuru penceresi yenilendi:** Windows koyu temasında okunmayan alan adları düzeltildi (pencere her zaman açık renkli); karakter sayaçları, hazır süre
  seçenekleri (Süresiz / 1 gün / 1 hafta / 1 ay / Tarih seç) ve yazdıkça güncellenen önizleme eklendi; başlık ve metin dolmadan "Yayınla" pasif, Enter tuşu yanlışlıkla yayınlamaz.
- **Rapor kaymaları giderildi (Excel ve PDF):** Cihaz raporunun Durum Raporu bölümünde sayı/tarih sütunlarının başlığı soldaydı, değerleri sağdaydı; artık başlık ve değer aynı hizada (sayı ve tarih ortada, metin solda). Excel'de de metin sütunlarının başlığı ortalı, değerleri solda duruyordu; tüm rapor tablolarında başlık artık değerle aynı hizada. PDF'te bölüm başlığı ("Durum Raporu") sayfanın en altında tek başına kalıp tablosu sonraki sayfaya geçiyordu; başlık artık tablosuyla birlikte taşınır. Arıza başlığı ile açıklaması aynıysa raporda iki kez yazılmaz ("Ekran gitti: Ekran gitti" yerine "Ekran gitti").
- **Faaliyet Kayıtları pencereleri yenilendi** (Öğrenci Faaliyet Kaydı, Faaliyet Türleri, Faaliyet Birimleri): diğer sayfalarla aynı açık renkli tasarım (Windows koyu temasında da okunur);
  alan adları üstte, "+ Yeni öğrenci / faaliyet türü / birim" kısayolları alan adının yanında; miktar için eksi/artı düğmeleri (bozuk çizilen sayı okları kaldırıldı) ve seçime göre
  "Kayıt özeti" (örn. Ayşe · Seminer · 3 SAAT · 30 puan). Türler ve birimler pencerelerinde koyu satır numarası şeridi kalktı; temiz liste, listenin altında "Yeni ... ekle" kartı,
  satıra çift tıklayınca düzenleme, seçim yokken Düzenle/Sil pasif, birim silmede kırmızı onay düğmeli açık temalı onay kutusu. Enter tuşu yanlışlıkla işlem yapmaz; işlevler ve sunucu çağrıları değişmedi.
- Ana panel: tıklanabilir özet kartları, bugünkü randevular, yaklaşan işlemler, günlük akış. **İptal edilen randevular ana panelde listelenmez** ve
  "Bugün planlanan seans" kartında sayılmaz (Randevu Yönetimi ve raporlar iptalleri eskisi gibi gösterir).
- Uzun form pencerelerinde (ör. Kullanıcı Oluştur, bakım/kalibrasyon/rezervasyon formları) alanlar kaydırılır, **İptal / Kaydet düğmeleri altta sabit** kalır;
  küçük ekranda ve yüksek Windows ekran ölçeğinde düğmeler ekranın dışında kalmaz. İçerik sığıyorsa kaydırma çubuğu çıkmaz.
- Bildirim merkezi (bakım/kalibrasyon, parola talepleri, onay bekleyen görevler).
- **Dışa Aktar düğmesi** tüm liste ve rapor sayfalarında aynı görünümde: beyaz zemin, yumuşak pembe çerçeve, "indir" ikonu; rapor gelene dek gri (tek ortak bileşen: `client/disa_aktar_dugmesi.py`).
- **Faaliyet Kayıtları** penceresinde öğrenci kutusu yalnızca adı gösterir; numara ve tür fare üstüne gelince ipucunda görünür (aynı adlı iki öğrenci varsa yalnızca o durumda numaranın son 4 hanesi eklenir).
- **Düğme ikonları:** sayfa üstündeki eylem düğmelerinde ve diğer ekranlardaki düğmelerde (Yenile, Yeni ..., Düzenle, Onayla, Geri Al vb.) renkli emoji yerine yan menüyle aynı çizgi ikonlar kullanılır
  (düğme gösterilince otomatik; `client/dugme_ikonlari.py`). Silme, iptal ve pasife alma düğmeleri koyu gri-lacivert görünür.
- Danışma Masası'nda (görev ekleme, görev düzenleme, rapor süzgeci) öğrenci yalnızca adıyla görünür; numara ve tür fare üstüne gelince ipucunda çıkar.
- **Tarih kutuları** tüm ekran ve pencerelerde aynı görünür: beyaz zemin, mavi çerçeve, sağda takvim ikonu; pasifken gri (`client/tarih_kutusu_stili.py`).
- **Dönem süzgecinde açıklama yazısı** satırın ortasında değil **üstünde** durur: hazır dönem seçiliyken «Kendi tarihlerinizi seçmek için «Tarih Aralığı»nı seçin»; "Tarih Aralığı" seçilince (tarih kutuları zaten
  ortada) yazı kalkar, yer açılır (Yönetim, Cihaz, Randevu, Puan, Faaliyet/Öğrenci, Danışma Masası raporları, Denetim Kayıtları, Oda Etkinlikleri).
- **Randevu Raporları** daha çok satır gösterir: özet kartları kompakt (111 → 68 px, açıklama tek satır, uzun ayrıntı fare ipucunda), tablo satırları 34 → 30 px, "Psikologlara Göre" ve "İptal Nedenleri" alttaki
  üç küçük tablodan daha çok dikey yer alır (3:2). 1366x768 pencerede bu tablolar 3 yerine 7 satır gösterir.
- **"Hayalet" düğmeler** (Yenile, Dönemler Hakkında, Önceki/Sonraki, Aktiflik Düzenle vb.) soluk gri-mavi yerine koyu mavi dolgulu, beyaz yazılı görünür; tarih kutuları ve açılır kutularla aynı yükseklikte.
- **Yönetim Raporları:** "Tarih Aralığı" seçilince tarih kutuları Dönem'in yanında açılır; 1366 px'lik ekranda hepsi (Dönem, tarihler, Rapor, düğmeler) tek satıra sığar, daha dar pencerede yalnızca sığmayan kısım alta iner. Eskiden her seferinde alta yeni bir satır açılıyordu.
- Kısa başarı bildirimleri (ör. "Randevu iptal edildi.") pencerenin altında, sol menü hariç sağdaki içerik alanının ortasında görünür.
- Sol menüde raporlar grupların sonunda toplanır (Öğrenci & Faaliyet Yönetimi'nde dört rapor, Yönetim & Denetim'de Yönetim Raporları en altta; Oda Yönetimi grubun başında).
- Yönetim Raporları: dönem karşılaştırması (önceki dönem kuralıyla), grafikler (sütun/çizgi/pasta), PDF/Excel;
  Bugün Merkezde, öğrenci, faaliyet, oda ve cihaz kullanım raporları.
- Liste sayfalarında Excel aktarımı ve sütun sıralama.

### Denetim (audit)

- Giriş, başarısız giriş, oluşturma, güncelleme, silme, iptal, rol ve cihaz durumu değişiklikleri denetim kaydına yazılır;
  istemci adresi, silinen veri ve önceki/yeni değerler dahil.
- Denetim kayıtları veritabanı tetikleyicileriyle değiştirilemez ve silinemez.
- Denetim Kayıtları ekranı: süzgeçler, ayrıntı penceresi, Excel aktarımı.

### Güvenlik

- Merkezi girdi koruması: NUL karakteri, taşan sayı ve 1 MiB üstü gövde reddedilir (içerik türüyle atlatılamaz).
- Hata yanıtlarında iç ayrıntı (SQL, iz, dosya yolu) gösterilmez; asıl neden sunucu günlüğüne yazılır.
- Depoda gizli bilgi yok; JWT anahtarı en az 32 karakter olmadan sunucu açılmaz; API dokümantasyon sayfaları varsayılan kapalı.
- İsteğe bağlı HTTPS (TLS) kurulum rehberi; sunucu kısıtlı yetkili veritabanı kullanıcısıyla çalışabilir.

### Yedekleme ve kurulum

- PostgreSQL yedekleme (tarih damgalı), günlük otomatik yedek (Windows Görev Zamanlayıcı, 05.00), 14 günlük temizlik
  (en yeni 3 yedek her zaman korunur), yeni veritabanına geri yükleme ve kayıt sayısı doğrulaması.
- Sunucunun Windows açılışında kendiliğinden başlaması; süre sınırı olmadan ve kapanırsa yeniden başlatılarak.
- Sistem Durumu sayfası (sürüm, şema, son yedek); veritabanı şeması uyumsuzsa anlaşılır uyarı ve doğrulama aracı.
- İlk yönetici oluşturma, kısıtlı veritabanı kullanıcısı ve personel/kullanıcı geçiş araçları.

### Performans ve ölçeklenme

- **Ana panel ve zil 30 saniyede bir yenilenir** (eskiden 60 sn): başka kullanıcının yaptığı değişiklik (duyuru, görev, arıza) en geç yarım dakikada görünür; bağlantı yokken 15 sn'de bir
  yeniden denenir. Üst çubuğa her sayfada çalışan **Yenile** düğmesi eklendi (F5 ile aynı; açık sayfayı ve zili hemen yeniler); eskiden Ana Panel, Faaliyet Kayıtları, Danışma Masası ve
  Rol & İzin gibi sayfalarda yenile düğmesi yoktu.
- **Sunucuya ulaşılamadığında ekran uzun süre donmaz:** bağlantı için en çok 3 sn beklenir (tüm isteklerde); ana panelde ve zilde bir turda ilk ağ hatasından sonra kalan istekler denenmez
  (eskiden her istek ayrı ayrı 10 sn beklediği için tek yenileme ~70 sn donduruyordu). Ana panelin üstünde "Sunucuya ulaşılamıyor" uyarısı çıkar, zil de bunu söyler; bağlantı gelince
  kendiliğinden toparlanır. Sunucu yokken kısa (en çok birkaç sn) takılma olabilir.
- **Veritabanı bağlantı havuzu** (`TKYS_DB_HAVUZ_BOYUTU`, varsayılan 10): Windows'ta her istek için yeni veritabanı bağlantısı açmanın maliyeti kalktı; kapatılan bağlantılar
  yeniden kullanılır, program ve sayfalar daha hızlı açılır. `0` havuzu kapatır (eski davranış). Eşzamanlı bağlantı sayısını sınırlamaz.
- Yetki Raporu'nun "son giriş" sorgusu için denetim tablosunda kısmi indeks (`ix_denetim_login_kullanici_tarih`); 1 milyon denetim kaydında rapor 3,5 sn → 50 ms. Yeni migration: `d4a8b6c2e913` (`alembic upgrade head`).
- Danışanlar ekranı tüm randevu geçmişini tek istekte çekmez: danışan başına randevu sayısı hafif bir uçtan (`/api/danisan-randevu-sayilari`) gelir, geçmiş danışan seçilince yalnızca o danışan için istenir (10 yıllık veride 47,7 MB / 5 sn → 216 KB / 92 ms). Süzgeçsiz `/api/randevular` en yeni 5000 kayıtla sınırlıdır; `X-Toplam-Kayit` başlığı gerçek toplamı bildirir.
- Randevu Raporu (özet) SQL'de gruplanır; tarih seçilmeden tüm zamanlar için 1,6 sn → 0,3 sn. Sonuç, satır satır hesapla birebir aynıdır (testle doğrulanır). Excel için `detay=true` değişmedi.

### Test ve kalite

- Birim, entegrasyon, kabul ve güvenlik testleri (SEC-T01 … SEC-T15); gerçek PostgreSQL testleri; GitHub Actions'ta her PR'da.
- Performans (Locust) ve GUI entegrasyon raporları; FR izlenebilirlik tablosu.
- Sunucu kodu bakımı kolaylaştırmak için konulara göre modüllere bölündü (`server/sunucu.py` 11.000+ satırdan ~1.000 satıra indi; kimlik doğrulama çekirdeği orada kalır).
  Davranış değişmedi: API şeması (OpenAPI) ve her ucun gerektirdiği izin, bölmeden önceki sürümle birebir aynıdır ve testlerle korunur.

### Bilinen sınırlar

- FR-012 günlük takvim ve FR-013 haftalık takvim için ayrı bir ekran yoktur; randevular Randevu Yönetimi listesinden,
  doluluk Oda Kullanımı ve Cihaz Uygunluk ekranlarından izlenir (bkz. `docs/requirements/FR_Izlenebilirlik_Tablosu.md`).
- HTTPS kurulumu isteğe bağlıdır; yapılmazsa istemci–sunucu trafiği ağda şifresiz gider.
