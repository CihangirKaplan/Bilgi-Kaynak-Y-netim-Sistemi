"""Rol & İzin Yönetimi: bir izin tek başına sekme açmıyorsa yöneticiye açıklayıcı not gösterir.

Bazı izinler yeni bir menü sekmesi değil, bir sayfanın İÇİNDEKİ düğmeleri açar (örn. "Rol atama" düğmesi
"Kullanıcı & Personel" sayfasındadır). Bu izni tek başına veren yönetici sekmenin görünmesini bekler ama görünmez.
Notlar menü tanımından (MENU) otomatik üretilir; menü değişirse notlar kendiliğinden güncel kalır.
"""

# Menüden çıkarılamayan, elle yazılan notlar (izin kodu -> not).
SABIT_NOTLAR = {
    "PERSONEL_TANIMLA": (
        "Bu izin, 'Kullanıcı & Personel' sayfasındaki personel listesini ve personel işlemlerini açar. "
        "Sayfanın kendisi 'Kullanıcı oluşturma' izniyle görünür; bu yüzden iki izin birlikte verilmelidir."
    ),
    "OGRENCI_KAYDI_SIL": (
        "Bu izin, 'Öğrenciler' sayfasındaki 'Süresi Dolan Kayıtlar' penceresinde kalıcı silme düğmesini açar. "
        "Sayfanın kendisi 'Faaliyet kayıtlarını düzenleme' izniyle görünür; bu yüzden iki izin birlikte verilmelidir."
    ),
    "ODA_ETKINLIK_YONET": (
        "Bu izin, 'Oda Etkinlikleri' sayfasındaki ekleme, düzenleme ve iptal düğmelerini açar. "
        "Sayfanın kendisi 'Oda etkinliklerini görüntüleme' izniyle görünür; bu yüzden iki izin birlikte verilmelidir."
    ),
    "IZIN_TANIMLA": (
        "Şu an sistemde bu izni kullanan bir sayfa, düğme ya da işlem yok; açıp kapatmak hiçbir şeyi değiştirmez."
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


def bagimlilik_notlari(menu, izin_kodlari, etiketler=None):
    """Her izin kodu için, o izin tek başına sekme açmıyorsa nedenini anlatan not üretir.

    menu: main_window.MENU ([(bölüm, [sayfa sözlüğü])]); izin_kodlari: main_window.IZIN_KODLARI.
    etiketler: {izin kodu: matriste görünen ad}; verilirse notlardaki izin adları matristekiyle aynı olur.
    Dönüş: {izin kodu: not metni}. Kendi başına bir sayfayı açan izinler için not yoktur.
    """
    adlar = {**_kod_adlari(izin_kodlari), **(etiketler or {})}
    sayfa_gerektirenler, birlikte_gerekenler, tek_basina_acanlar = _analiz(menu, izin_kodlari)

    parcalar = {}                                         # izin kodu -> not cümleleri
    for kod, sayfalar in sayfa_gerektirenler.items():
        if kod in tek_basina_acanlar:
            continue                                      # bu izin zaten başka bir sayfayı tek başına açıyor
        benzersiz = list(dict.fromkeys(sayfalar))
        sayfa_adlari = _liste([sayfa for sayfa, _ in benzersiz])
        gerekenler = _liste(list(dict.fromkeys(" ve ".join(adlar.get(k, k) for k in kodlar) for _, kodlar in benzersiz)))
        parcalar.setdefault(kod, []).append(
            f"Bu izin tek başına yeni bir sekme açmaz; {sayfa_adlari} sayfasının içindeki düğmeleri açar. "
            f"Kişinin o sayfayı görebilmesi için {gerekenler} izni de verilmelidir."
        )
    for kod, sayfalar in birlikte_gerekenler.items():
        if kod in tek_basina_acanlar:
            # Bu izin başka bir sayfayı tek başına açıyor, ama bazı sayfalar için diğer izinlerle BİRLİKTE de gerekiyor.
            if len(sayfalar) == 1:
                sayfa, digerleri = sayfalar[0]
                parcalar.setdefault(kod, []).append(
                    f"Ayrıca '{sayfa}' sayfasının görünmesi için bu izin, {_liste([adlar.get(k, k) for k in digerleri])} izni ile birlikte verilmelidir."
                )
            else:
                parcalar.setdefault(kod, []).append(
                    f"Ayrıca {_liste([sayfa for sayfa, _ in sayfalar])} sayfalarının görünmesi için bu izin, o sayfaların kendi izniyle birlikte verilmelidir."
                )
            continue
        for sayfa, digerleri in sayfalar:
            if not any(f"'{sayfa}'" in c for c in parcalar.get(kod, [])):
                parcalar.setdefault(kod, []).append(
                    f"'{sayfa}' sayfası, bu izin ile birlikte {_liste([adlar.get(k, k) for k in digerleri])} izni de verildiğinde "
                    f"görünür. Tek başına sekme açmaz."
                )
    for kod, sayfalar in aksiyon_ek_notlari(menu, izin_kodlari).items():
        for sayfa, gerekli in dict.fromkeys((s_, g) for s_, g in sayfalar):
            parcalar.setdefault(kod, []).append(
                f"'{sayfa}' sayfasındaki bu düğmenin açtığı pencere ek veri yükler; çalışması için ayrıca "
                f"{_liste([adlar.get(k, k) for k in gerekli])} izni de verilmelidir."
            )
    notlar = {kod: " ".join(dict.fromkeys(cumleler)) for kod, cumleler in parcalar.items()}
    for kod, metin in SABIT_NOTLAR.items():
        notlar.setdefault(kod, metin)
    return notlar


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
    return bagimlilik_notlari(main_window.MENU, main_window.IZIN_KODLARI, etiketler_matristen(matris_verisi))


def not_getir(izin_kodu, matris_verisi=None):
    """Verilen izin kodu için not metni; not gerekmiyorsa None."""
    return izin_notlari(matris_verisi).get(izin_kodu)


def onkosullari_getir():
    """Uygulamanın gerçek menüsünden üretilmiş ön koşul tablosu."""
    import client.main_window as main_window                                    # tembel içe aktarma: dairesel bağımlılığı önler
    return onkosullar(main_window.MENU, main_window.IZIN_KODLARI)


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
    return tamamlama_tablosu(main_window.MENU, main_window.IZIN_KODLARI)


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
def izin_gruplari(kodlar, menu, izin_kodlari, tablo=None):
    """Matristeki izinleri bağlılıklarına göre gruplar ve sıralar: bağlı izinler yan yana, temel izin önce.

    kodlar: matristeki izin kodları (mevcut sıralarıyla). Dönüş: [(kod, grup_no | None)] YENİ sırayla. Birbirine bağlı izinler (ör. Takvim,
    Oda durumu, Randevu oluştur/düzenle/iptal) aynı grup_no'yu alır; hiçbir izne bağlı olmayan izinler None alır ve gruplardan SONRA, mevcut
    sıralarıyla gelir. Gruplar menüdeki sayfa sırasına göre dizilir; grup içinde önce az ön koşulu olan (temel) izinler gelir."""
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
    sonuc += [(k, None) for k in sorted(yalnizlar, key=lambda k: konum[k])]
    return sonuc


def izin_gruplarini_getir(kodlar):
    """Uygulamanın gerçek menüsüne göre matristeki izinlerin grupları: [(kod, grup_no | None)] yeni sırayla."""
    import client.main_window as main_window                                    # tembel içe aktarma: dairesel bağımlılığı önler
    return izin_gruplari(kodlar, main_window.MENU, main_window.IZIN_KODLARI)
