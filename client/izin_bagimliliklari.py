"""Rol & İzin Yönetimi: bir izin tek başına sekme açmıyorsa yöneticiye açıklayıcı not gösterir.

Bazı izinler yeni bir menü sekmesi değil, bir sayfanın İÇİNDEKİ düğmeleri açar (örn. "Rol atama" düğmesi
"Kullanıcı & Personel" sayfasındadır). Bu izni tek başına veren yönetici sekmenin görünmesini bekler ama görünmez.
Notlar menü tanımından (MENU) otomatik üretilir; menü değişirse notlar kendiliğinden güncel kalır.
"""

# Menüden çıkarılamayan, elle yazılan notlar (izin kodu -> not).
SABIT_NOTLAR = {
    "PERSONEL_TANIMLA": (
        "Bu izin 'Kullanıcı & Personel' sayfasındaki personel listesini ve personel işlemlerini açar. "
        "Tek başına yeni bir sekme açmaz.\n\n"
        "Birlikte verilmesi gerekenler:\n"
        "  •  Kullanıcı oluşturma: 'Kullanıcı & Personel' sayfasının görünmesi için"
    ),
    "OGRENCI_KAYDI_SIL": (
        "Bu izin 'Öğrenciler' sayfasındaki 'Süresi Dolan Kayıtlar' penceresinde kalıcı silme düğmesini açar. "
        "Tek başına yeni bir sekme açmaz.\n\n"
        "Birlikte verilmesi gerekenler:\n"
        "  •  Faaliyet kayıtlarını düzenleme: 'Öğrenciler' sayfasının görünmesi için"
    ),
    "ODA_ETKINLIK_YONET": (
        "Bu izin 'Oda Etkinlikleri' sayfasındaki ekleme, düzenleme ve iptal düğmelerini açar. "
        "Tek başına yeni bir sekme açmaz.\n\n"
        "Birlikte verilmesi gerekenler:\n"
        "  •  Oda etkinliklerini görüntüleme: 'Oda Etkinlikleri' sayfasının görünmesi için"
    ),
    "DANISMA_OTURUMU_YONET": (
        "Bu izin 'Danışma Masası' sayfasını açar: danışma masasında nöbet tutan öğrencinin kendi vardiyasını başlatması, bitirmesi ve "
        "geçmişini görmesi.\n\n"
        "Yalnızca Danışma Öğrencisi rolü içindir. Bu panel kullanıcının kendi öğrenci kaydına bağlıdır; bu yüzden başka rollere "
        "verilemez (verilse de sayfa açılmaz)."
    ),
    "IZIN_TANIMLA": (
        "Bu izin şu an hiçbir sayfada, düğmede ya da işlemde kullanılmıyor; açıp kapatmak hiçbir şeyi değiştirmez."
    ),
    "RANDEVU_RAPORU_KENDI": (
        "Bu izin 'Randevu Raporları' sayfasını açar; rapor yalnızca kişinin KENDİ randevularını gösterir (psikolog için).\n\n"
        "Aynı rolde 'Rapor: Tüm Randevular' da varsa kişi tüm psikologların randevularını görür. İkisi de yoksa sayfa görünmez."
    ),
    "RANDEVU_RAPORU_TUMU": (
        "Bu izin 'Randevu Raporları' sayfasını açar ve TÜM psikologların randevularını gösterir: danışan kodu, yaş grubu, terapi türü, "
        "iptal nedeni ve Excel/PDF aktarımı dahil.\n\n"
        "Klinik bilgi içerdiği için yalnızca bu bilgileri izlemesi gereken rollere verin (varsayılan: Memur, Müdür, Sistem Admin). "
        "Kendi randevularını görmesi yeterli olan roller için 'Rapor: Kendi Randevuları' iznini kullanın."
    ),
}


def _kod_adlari(izin_kodlari):
    """Tek kodlu izin adlarından 'kod -> görünen izin adı' sözlüğü (not metinlerinde kullanılır)."""
    return {kodlar[0]: ad for ad, kodlar in izin_kodlari.items() if len(kodlar) == 1}


def _liste(adlar):
    adlar = [f"'{ad}'" for ad in adlar]
    return adlar[0] if len(adlar) == 1 else ", ".join(adlar[:-1]) + " ve " + adlar[-1]


def sayfa_kodlari(oge, izin_kodlari):
    """Sayfanın görünmesi için gereken tüm izin kodları: kapı izni + menü öğesindeki `ek_izin`ler. Kapı izni yoksa None."""
    kapi = izin_kodlari.get(oge.get("izin"))
    if not kapi:
        return None
    ek = tuple(kod for ad in oge.get("ek_izin", ()) for kod in izin_kodlari.get(ad, ()))
    return tuple(dict.fromkeys(tuple(kapi) + ek))


def _analiz(menu, izin_kodlari):
    """Menüyü tarar: hangi izin hangi sayfanın düğmesini açıyor, hangi sayfa birden çok izin istiyor.

    Dönüş: (sayfa_gerektirenler, birlikte_gerekenler, tek_basina_acanlar)
      sayfa_gerektirenler: {kod: [(sayfa adı, (sayfayı açan izin kodları))]}   -> düğme izinleri
      birlikte_gerekenler: {kod: [(sayfa adı, (diğer izin kodları))]}          -> sayfa birden çok izin ister
      tek_basina_acanlar: kendi başına bir sayfayı açan izin kodları
    """
    sayfa_gerektirenler = {}
    birlikte_gerekenler = {}
    tek_basina_acanlar = set()

    for _, ogeler in menu:
        for oge in ogeler:
            kodlar = sayfa_kodlari(oge, izin_kodlari)
            if not kodlar:
                continue                                  # izinsiz (ana panel) ya da birleşik izinli sayfa
            if len(kodlar) == 1:
                tek_basina_acanlar.add(kodlar[0])
            else:
                for kod in kodlar:
                    digerleri = tuple(k for k in kodlar if k != kod)
                    birlikte_gerekenler.setdefault(kod, []).append((oge["ad"], digerleri))

            for _, aksiyon_izni in oge.get("aksiyon", []):
                for kod in izin_kodlari.get(aksiyon_izni, ()):
                    if kod not in kodlar:
                        sayfa_gerektirenler.setdefault(kod, []).append((oge["ad"], tuple(kodlar)))
    return sayfa_gerektirenler, birlikte_gerekenler, tek_basina_acanlar


def aksiyon_ek_notlari(menu, izin_kodlari):
    """Sayfanın düğmeleri başka izinlerle çalışıyorsa: {düğme izni kodu: [(sayfa adı, (ek izin kodları))]}.

    Düğmenin açtığı pencere (ör. 'Yeni Bakım Kaydı') ek bir veriyi yükler ve o veri için ayrı izin ister. Sayfayı görünmez yapmaz;
    yalnızca not olarak gösterilir (ön koşul sayılmaz, hiçbir rol bu yüzden kilitlenmez)."""
    sonuc = {}
    for _, ogeler in menu:
        for oge in ogeler:
            for etiket, aksiyon_izni in oge.get("aksiyon", []):
                kapsam = oge.get("aksiyon_ek_izin_icin")
                ek = tuple(kod for ad in oge.get("aksiyon_ek_izin", ()) for kod in izin_kodlari.get(ad, ())) \
                    if kapsam is None or etiket in kapsam else ()
                for kod in izin_kodlari.get(aksiyon_izni, ()) if ek else ():
                    gerekli = tuple(k for k in ek if k != kod)
                    if gerekli:
                        sonuc.setdefault(kod, []).append((oge["ad"], gerekli))
    return sonuc


def _sayfalar_metni(sayfalar, cogul_eki="sayfalarının", tekil_eki="sayfasının"):
    """["A"] -> "'A' sayfasının", ["A", "B"] -> "'A' ve 'B' sayfalarının"."""
    sayfalar = list(dict.fromkeys(sayfalar))
    return f"{_liste(sayfalar)} {tekil_eki if len(sayfalar) == 1 else cogul_eki}"


def _neden(gorunme_sayfalari, veri_sayfalari):
    """Gereken iznin nedeni: hangi sayfa görünsün diye, hangi pencere liste yüklesin diye."""
    parcalar = []
    if gorunme_sayfalari:
        parcalar.append(f"{_sayfalar_metni(gorunme_sayfalari)} görünmesi için")
    if veri_sayfalari:
        parcalar.append(f"{_sayfalar_metni(veri_sayfalari, 'sayfalarındaki pencereler', 'sayfasındaki pencere')} bu listeyi yüklediği için")
    return "; ".join(parcalar)


def bagimlilik_notlari(menu, izin_kodlari, etiketler=None):
    """Her izin kodu için, o izin başka izinlere bağlıysa sade bir açıklama üretir.

    Metin üç kısımdan oluşur: (1) bu izin ne açar, (2) madde madde "Birlikte verilmesi gerekenler" ve her birinin nedeni,
    (3) tek başına bir sayfa açan izinler için, başka bir sayfa için gereken ek uyarı. menu: main_window.IZIN_MENUSU;
    izin_kodlari: main_window.IZIN_KODLARI. etiketler: {izin kodu: matriste görünen ad}; verilirse notlardaki izin adları
    matristekiyle aynı olur. Dönüş: {izin kodu: not metni}. Başka izne bağlı olmayan izinler için not yoktur.
    """
    adlar = {**_kod_adlari(izin_kodlari), **(etiketler or {})}
    sayfa_gerektirenler, birlikte_gerekenler, tek_basina_acanlar = _analiz(menu, izin_kodlari)
    ek_notlari = aksiyon_ek_notlari(menu, izin_kodlari)

    def ad(kod):
        return adlar.get(kod, kod)

    notlar = {}
    for kod in dict.fromkeys([*sayfa_gerektirenler, *birlikte_gerekenler, *ek_notlari]):
        tek = kod in tek_basina_acanlar
        dugme_sayfalari = [] if tek else list(dict.fromkeys(sayfa for sayfa, _ in sayfa_gerektirenler.get(kod, [])))
        birlikte_sayfalari = list(dict.fromkeys(sayfa for sayfa, _ in birlikte_gerekenler.get(kod, [])))

        gorunme = {}                                      # gereken izin kodu -> sayfalar (görünmesi için)
        veri = {}                                         # gereken izin kodu -> sayfalar (pencere listeyi yüklesin diye)
        if not tek:
            for sayfa, kodlar in sayfa_gerektirenler.get(kod, []):
                for k in kodlar:
                    gorunme.setdefault(k, []).append(sayfa)
            for sayfa, digerleri in birlikte_gerekenler.get(kod, []):
                for k in digerleri:
                    gorunme.setdefault(k, []).append(sayfa)
        for sayfa, gerekli in ek_notlari.get(kod, []):
            for k in gerekli:
                veri.setdefault(k, []).append(sayfa)
        gerekenler = [(ad(k), _neden(gorunme.get(k, []), veri.get(k, []))) for k in dict.fromkeys([*gorunme, *veri])]

        cumleler = []
        if dugme_sayfalari and birlikte_sayfalari:
            cumleler.append(
                f"Bu izin tek başına yeni bir sekme açmaz. {_sayfalar_metni(dugme_sayfalari, 'sayfalarındaki', 'sayfasındaki')} düğmeleri açar "
                f"ve {_sayfalar_metni(birlikte_sayfalari, 'sayfalarını', 'sayfasını')} diğer izinlerle birlikte açar."
            )
        elif dugme_sayfalari:
            cumleler.append(
                f"Bu izin tek başına yeni bir sekme açmaz. {_sayfalar_metni(dugme_sayfalari, 'sayfalarındaki', 'sayfasındaki')} düğmeleri açar."
            )
        elif not tek:
            cumleler.append(
                f"Bu izin tek başına yeni bir sekme açmaz. {_sayfalar_metni(birlikte_sayfalari, 'sayfalarını', 'sayfasını')} "
                f"diğer izinlerle birlikte açar."
            )
        else:
            kendi = _tek_basina_sayfalari(menu, izin_kodlari, kod)
            if kendi:
                cumleler.append(f"Bu izin {_sayfalar_metni(kendi, 'sayfalarını', 'sayfasını')} tek başına açar.")
        if gerekenler:
            baslik = "Bazı düğmelerin çalışması için ayrıca verilmelidir:" if tek else "Birlikte verilmesi gerekenler:"
            cumleler.append(baslik + "\n" + "\n".join(f"  •  {k}: {neden}" for k, neden in gerekenler))
        if tek:
            ek_sayfalar = list(dict.fromkeys((s_, tuple(d_)) for s_, d_ in birlikte_gerekenler.get(kod, [])))
            if ek_sayfalar:
                cumleler.append(
                    "Şu sayfaların görünmesi için de başka izinlerle birlikte verilmelidir:\n"
                    + "\n".join(f"  •  '{sayfa}' sayfası: {_liste([ad(k) for k in digerleri])} ile" for sayfa, digerleri in ek_sayfalar)
                )
        if tek and not gerekenler and not birlikte_sayfalari:
            continue                                      # kendi başına bir sayfayı açan ve bağımlılığı olmayan izin: not gerekmez
        notlar[kod] = "\n\n".join(cumleler)

    for kod, metin in SABIT_NOTLAR.items():
        notlar.setdefault(kod, metin)
    return notlar


def _tek_basina_sayfalari(menu, izin_kodlari, kod):
    """Bu izin tek başına hangi sayfaları açıyor (kapı izni yalnızca bu koddan oluşan sayfalar)."""
    sonuc = []
    for _, ogeler in menu:
        for oge in ogeler:
            kapi = izin_kodlari.get(oge.get("izin"), ())
            if tuple(kapi) == (kod,) and oge["ad"] not in sonuc:
                sonuc.append(oge["ad"])
    return sonuc


# Menüden çıkarılamayan ön koşullar (izin kodu -> [(sayfa adı, (önce gereken izin kodları))]).
SABIT_ONKOSULLAR = {
    "PERSONEL_TANIMLA": [("Kullanıcı & Personel", ("KULLANICI_OLUSTUR",))],
    "OGRENCI_KAYDI_SIL": [("Öğrenciler", ("FAALIYET_KAYITLARI_DUZENLE",))],      # silme düğmesi Öğrenciler sayfasındaki pencerede
    "ODA_ETKINLIK_YONET": [("Oda Etkinlikleri", ("ODA_ETKINLIK_GORUNTULE",))],   # ekle/düzenle/iptal düğmeleri Oda Etkinlikleri sayfasında
}

# Menüde (sayfa kapısı ya da düğme olarak) hiç geçmeyen ama başka bir izne bağlı OLMAYAN izinler. Yeni bir izin menüde geçmiyorsa ya
# SABIT_ONKOSULLAR'a (hangi sayfaya bağlı olduğu) ya da buraya (neden bağımsız olduğu) yazılmalıdır; test bunu denetler.
BAGIMSIZ_IZINLER = {
    "DUYURU_YONET": "Ana paneldeki duyuru düğmeleri; ana panel her role açıktır, başka izin gerekmez.",
    "RANDEVU_RAPORU_KENDI": "Randevu Raporları sayfasını iki rapor izninden biri açar (menüde birleşik izin); başka izin gerekmez.",
    "RANDEVU_RAPORU_TUMU": "Randevu Raporları sayfasını iki rapor izninden biri açar (menüde birleşik izin); başka izin gerekmez.",
}


def onkosullar(menu, izin_kodlari):
    """Bir izin ancak şu izin(ler) varken işe yarar: {kod: [(sayfa adı, (gereken kodlar))]}.

    Köşeli liste 'seçenekler'dir: seçeneklerden BİRİNİN tamamı varsa ön koşul sağlanmış sayılır (bir düğme izni
    birden çok sayfada kullanılıyorsa, o sayfalardan herhangi biri yeter). Birlikte verilmesi gereken izinler
    (örn. Oda ekleme + Oda düzenleme) ön koşul sayılmaz; hangisinin önce geleceği belli olmadığı için karşılıklı
    kilitlenirdi, onlar yalnızca not olarak gösterilir.
    """
    sayfa_gerektirenler, _, tek_basina_acanlar = _analiz(menu, izin_kodlari)
    sonuc = {
        kod: list(dict.fromkeys(sayfalar))
        for kod, sayfalar in sayfa_gerektirenler.items()
        if kod not in tek_basina_acanlar
    }
    for kod, secenekler in SABIT_ONKOSULLAR.items():
        sonuc.setdefault(kod, list(secenekler))
    return sonuc


def eksik_onkosullar(izin_kodu, rolun_izin_kodlari, onkosul_tablosu):
    """Rolde olmayan ön koşulları döndürür (ön koşul sağlanmışsa ya da yoksa boş liste).

    rolun_izin_kodlari: o rolün şu an sahip olduğu izin kodları. Dönüş: [(sayfa adı, (gereken kodlar))] seçenekleri.
    """
    secenekler = onkosul_tablosu.get(izin_kodu)
    if not secenekler:
        return []
    sahip = set(rolun_izin_kodlari)
    if any(set(kodlar) <= sahip for _, kodlar in secenekler):
        return []
    return list(secenekler)


def onkosul_metni(secenekler, etiketler=None):
    """Eksik ön koşulu insan diliyle yazar: "'Kullanıcı oluşturma'" ya da "'A' ya da 'B'"."""
    etiketler = etiketler or {}
    parcalar = [" ve ".join(f"'{etiketler.get(k, k)}'" for k in kodlar) for _, kodlar in secenekler]
    return " ya da ".join(dict.fromkeys(parcalar))


def etiketler_matristen(matris_verisi):
    """Matris yanıtındaki izin listesinden {izin kodu: görünen ad} çıkarır."""
    return {
        izin["izin_adi"]: izin.get("gorunen_ad") or izin["izin_adi"]
        for izin in (matris_verisi or {}).get("izinler", [])
        if izin.get("izin_adi")
    }


def izin_notlari(matris_verisi=None):
    """Uygulamanın gerçek menüsünden üretilmiş notlar; izin adları matristekiyle aynıdır."""
    import client.main_window as main_window                                    # tembel içe aktarma: dairesel bağımlılığı önler
    return bagimlilik_notlari(main_window.IZIN_MENUSU, main_window.IZIN_KODLARI, etiketler_matristen(matris_verisi))


def not_getir(izin_kodu, matris_verisi=None):
    """Verilen izin kodu için not metni; not gerekmiyorsa None."""
    return izin_notlari(matris_verisi).get(izin_kodu)


def onkosullari_getir():
    """Uygulamanın gerçek menüsünden üretilmiş ön koşul tablosu."""
    import client.main_window as main_window                                    # tembel içe aktarma: dairesel bağımlılığı önler
    return onkosullar(main_window.IZIN_MENUSU, main_window.IZIN_KODLARI)


# ---------------------------------------------------------------- otomatik tamamlama (İzin Düzenle ve rol denetimi)
def tamamlama_tablosu(menu, izin_kodlari):
    """Bir izin verilirken rolde ayrıca bulunması gereken izinler: {kod: {"onkosul": seçenekler, "ek": {kodlar}, "es": {kodlar}}}.

    onkosul: izni çalıştıran sayfanın izinleri (seçeneklerden biri yeter; yoksa ilki eklenir).
    ek:      düğmenin açtığı pencerenin yüklediği veriler için gereken izinler (aksiyon_ek_izin).
    es:      sayfanın KENDİ kapı izinleri için: kapıdaki diğer izinler ve sayfanın açılışta yüklediği veriler için gereken `ek_izin`ler
             (örn. Oda ekleme ↔ Oda düzenleme + Oda listesi; Cihaz envanterini yönetme → Cihaz uygunluğunu görüntüleme).
    En az yetki ilkesi: yalnızca sayfanın kapı iznine ve düğme izinlerine bir şey eklenir. Başka bir sayfa için yüklenen veri izinleri
    (ör. Randevu takvimini görüntüleme, Oda kullanım durumunu görüntüleme) tek başına çalışır, kendiliğinden başka izin getirmez."""
    tablo = {}

    def satir(kod):
        return tablo.setdefault(kod, {"onkosul": [], "ek": set(), "es": set()})

    for kod, secenekler in onkosullar(menu, izin_kodlari).items():
        satir(kod)["onkosul"] = secenekler
    for kod, sayfalar in aksiyon_ek_notlari(menu, izin_kodlari).items():
        for _, gerekli in sayfalar:
            satir(kod)["ek"].update(gerekli)
    for _, ogeler in menu:
        for oge in ogeler:
            kapi = tuple(izin_kodlari.get(oge.get("izin"), ()))
            if not kapi:
                continue                                  # izinsiz ya da birleşik (sanal) izinli sayfa
            ek = tuple(kod for ad in oge.get("ek_izin", ()) for kod in izin_kodlari.get(ad, ()))
            for kod in kapi:
                satir(kod)["es"].update((set(kapi) - {kod}) | set(ek))
    return {kod: v for kod, v in tablo.items() if v["onkosul"] or v["ek"] or v["es"]}


def eksik_izinler(izin_kodu, rolun_izin_kodlari, tablo, tanimli=None):
    """Bu izin rolde işe yarasın diye rolde olmayıp eklenmesi gereken izin kodları (zincirleme; boşsa sorun yok).

    tanimli: sistemde tanımlı izin kodları; verilirse yalnızca onlar önerilir (tanımsız izin eklenemez)."""
    sahip = set(rolun_izin_kodlari) | {izin_kodu}
    eklenecek, kuyruk = set(), [izin_kodu]
    while kuyruk:
        kod = kuyruk.pop()
        satir = tablo.get(kod)
        if not satir:
            continue
        gerekli = set(satir["ek"]) | set(satir["es"])
        secenekler = satir["onkosul"]
        if secenekler and not any(set(kodlar) <= (sahip | eklenecek) for _, kodlar in secenekler):
            gerekli |= set(secenekler[0][1])
        for k in gerekli - sahip - eklenecek:
            if tanimli is None or k in tanimli:
                eklenecek.add(k)
                kuyruk.append(k)
    return eklenecek


def tamamlama_tablosunu_getir():
    """Uygulamanın gerçek menüsünden üretilmiş tamamlama tablosu."""
    import client.main_window as main_window                                    # tembel içe aktarma: dairesel bağımlılığı önler
    return tamamlama_tablosu(main_window.IZIN_MENUSU, main_window.IZIN_KODLARI)


def rol_eksikleri(rolun_izin_kodlari, tablo, tanimli=None):
    """Rolün sahip olduğu izinlerin işe yaraması için rolde eksik olan izin kodları (rol denetimi)."""
    eksik = set()
    for kod in rolun_izin_kodlari:
        eksik |= eksik_izinler(kod, rolun_izin_kodlari, tablo, tanimli)
    return eksik


def etkilenen_izinler(kaldirilan, rolun_izin_kodlari, tablo):
    """`kaldirilan` izin rolden alınırsa, kaldırmadan ÖNCE çalışan ama SONRA işe yaramaz hale gelecek izinler (zincirleme).

    Zaten eksik olan (eski tutarsızlık) izinlere dokunulmaz; yalnızca bu kaldırma yüzünden bozulanlar döner."""
    sahip = set(rolun_izin_kodlari)
    kalan = sahip - {kaldirilan}
    etkilenen = set()
    degisti = True
    while degisti:
        degisti = False
        for kod in sorted(kalan):
            if not eksik_izinler(kod, sahip, tablo) and eksik_izinler(kod, kalan, tablo):
                kalan.discard(kod)
                etkilenen.add(kod)
                degisti = True
    return etkilenen


# ---------------------------------------------------------------- matriste bağlı izinlerin gruplanması (yan yana sıralama ve renk)
# Başka izne bağlı olmayan rapor izinleri: matriste bağımsız izinlerin sonunda, bu sırayla tek blokta durur ("Rapor: ..." izinleri bir arada).
# "Rapor: Cihaz" da bağımsızdır: cihaz süzgeci listesini kendi izniyle yükler (Cihaz uygunluğu iznine bağlı değil).
RAPOR_IZIN_SIRASI = (
    "RANDEVU_RAPORU_KENDI", "RANDEVU_RAPORU_TUMU", "OGRENCI_FAALIYET_RAPORLARI", "CIHAZ_RAPORLARI_GORUNTULE", "DANISMA_OTURUMU_GORUNTULE",
    "YONETIM_RAPORLARI_GORUNTULE",
)


def izin_gruplari(kodlar, menu, izin_kodlari, tablo=None):
    """Matristeki izinleri bağlılıklarına göre gruplar ve sıralar: bağlı izinler yan yana, temel izin önce.

    kodlar: matristeki izin kodları (mevcut sıralarıyla). Dönüş: [(kod, grup_no | None)] YENİ sırayla. Birbirine bağlı izinler (ör. Takvim,
    Oda durumu, Randevu oluştur/düzenle/iptal) aynı grup_no'yu alır; hiçbir izne bağlı olmayan izinler None alır ve gruplardan SONRA, mevcut
    sıralarıyla gelir; bağımsız rapor izinleri ("Rapor: ...") bunların da sonunda tek blok olur. Gruplar menüdeki sayfa sırasına göre dizilir; grup içinde önce az ön koşulu olan (temel) izinler gelir."""
    kodlar = list(kodlar)
    mevcut = set(kodlar)
    tablo = tablo if tablo is not None else tamamlama_tablosu(menu, izin_kodlari)

    gerekenler = {}                                           # kod -> bu iznin çalışması için gereken (matriste bulunan) diğer izinler
    for kod in kodlar:
        gerekenler[kod] = {k for k in eksik_izinler(kod, set(), tablo) if k in mevcut and k != kod}

    ebeveyn = {kod: kod for kod in kodlar}                    # birleşim-bulma: bağ olan izinleri aynı kümeye koy

    def bul(x):
        while ebeveyn[x] != x:
            ebeveyn[x] = ebeveyn[ebeveyn[x]]
            x = ebeveyn[x]
        return x

    for kod, gerek in gerekenler.items():
        for g in gerek:
            ebeveyn[bul(g)] = bul(kod)

    kumeler = {}
    for kod in kodlar:
        kumeler.setdefault(bul(kod), []).append(kod)

    menu_sirasi = {}                                          # kod -> menüde ilk geçtiği sayfanın sırası
    sira = 0
    for _, ogeler in menu:
        for oge in ogeler:
            adlar = [oge.get("izin")] + list(oge.get("ek_izin", ())) + list(oge.get("aksiyon_ek_izin", ())) + [a[1] for a in oge.get("aksiyon", [])]
            for ad in adlar:
                for kod in izin_kodlari.get(ad, ()):
                    menu_sirasi.setdefault(kod, sira)
            sira += 1
    konum = {kod: i for i, kod in enumerate(kodlar)}

    gruplar = [uyeler for uyeler in kumeler.values() if len(uyeler) > 1]
    yalnizlar = [uyeler[0] for uyeler in kumeler.values() if len(uyeler) == 1]
    gruplar.sort(key=lambda uyeler: min(menu_sirasi.get(k, 10 ** 6 + konum[k]) for k in uyeler))

    sonuc = []
    for no, uyeler in enumerate(gruplar):
        uyeler.sort(key=lambda k: (len(gerekenler[k]), menu_sirasi.get(k, 10 ** 6), konum[k]))
        sonuc += [(k, no) for k in uyeler]
    rapor_izinleri = [k for k in RAPOR_IZIN_SIRASI if k in yalnizlar]
    digerleri = sorted((k for k in yalnizlar if k not in rapor_izinleri), key=lambda k: konum[k])
    sonuc += [(k, None) for k in digerleri + rapor_izinleri]                     # bağımsızlar mevcut sırasıyla, rapor izinleri en sonda tek blok
    return sonuc


def izin_gruplarini_getir(kodlar):
    """Uygulamanın gerçek menüsüne göre matristeki izinlerin grupları: [(kod, grup_no | None)] yeni sırayla."""
    import client.main_window as main_window                                    # tembel içe aktarma: dairesel bağımlılığı önler
    return izin_gruplari(kodlar, main_window.IZIN_MENUSU, main_window.IZIN_KODLARI)


# Yalnızca belirli role anlamlı izinler: izin kodu -> ({izinli rol adları (sunucudaki teknik ad)}, o rolün görünen adı).
# main_window.IZIN_SADECE_ROL ile aynı kural (orada istemci rol anahtarıyla); test ikisinin tutarlı olduğunu denetler.
ROL_KISITLI_IZINLER = {
    "DANISMA_OTURUMU_YONET": ({"DANISMA_OGRENCISI"}, "Danışma Öğrencisi"),
}


def izin_kisiti(izin_kodu):
    """Bu izin yalnızca belirli rollere anlamlıysa ({izinli teknik rol adları}, görünen rol adı); değilse None."""
    return ROL_KISITLI_IZINLER.get(izin_kodu)


def rol_icin_gecerli_mi(izin_kodu, rol_adi):
    """İzin bu rolde anlamlı mı? Kısıtı olmayan izinler her rolde geçerlidir; ADMIN her zaman geçerli sayılır."""
    kisit = izin_kisiti(izin_kodu)
    adi = str(rol_adi or "").strip().upper()
    return kisit is None or adi == "ADMIN" or adi in kisit[0]


def gecersiz_atamalar(matris_verisi):
    """Rolde olup o rol için anlamsız izinler: {rol_id: [izin kodları]} (ADMIN hariç). Örn. 'deneme' rolünde Danışma Oturumu Yönet."""
    id_kod = {i["izin_id"]: i["izin_adi"] for i in matris_verisi.get("izinler", []) if i.get("izin_adi")}
    roller = {r["rol_id"]: r for r in matris_verisi.get("roller", [])}
    sonuc = {}
    for rol_id_metni, izin_idleri in matris_verisi.get("rol_izin_map", {}).items():
        rol = roller.get(int(rol_id_metni)) if str(rol_id_metni).lstrip("-").isdigit() else None
        if not rol:
            continue
        for izin_id in izin_idleri:
            kod = id_kod.get(izin_id)
            if kod and not rol_icin_gecerli_mi(kod, rol.get("rol_adi")):
                sonuc.setdefault(rol["rol_id"], []).append(kod)
    return sonuc
