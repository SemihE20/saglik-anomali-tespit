import random
from datetime import datetime, date, timedelta

BASLANGIC = datetime(2026, 11, 28, 0, 0)
BITIS = datetime(2026, 12, 11, 18, 0)

UZMANLIKLAR = [(1, 'Kardiyoloji'), (2, 'Dahiliye'), (3, 'Endokrinoloji'),
               (4, 'Göğüs Hastalıkları'), (5, 'Nöroloji'), (6, 'Enfeksiyon Hastalıkları')]

OLCUM_TURLERI = [
    (1, 'Nabız', 'bpm', 78, 9, 45, 120),
    (2, 'Kan Şekeri', 'mg/dL', 105, 18, 60, 180),
    (3, 'Vücut Isısı', '°C', 36.7, 0.35, 35.0, 38.5),
    (4, 'Oksijen Satürasyonu', '%', 97, 1.3, 92, None),
]
ESIK = {t[0]: (t[5], t[6]) for t in OLCUM_TURLERI}

ADLAR_K = ['Ayşe', 'Zeynep', 'Elif', 'Fatma', 'Merve', 'Esra', 'Selin', 'Deniz', 'Ece', 'Büşra', 'Gizem', 'Hatice',
           'Nur', 'Derya', 'Sevgi', 'Melike', 'İrem', 'Aslı', 'Gül', 'Canan', 'Seda', 'Damla', 'Özge', 'Pınar']
ADLAR_E = ['Ali', 'Mehmet', 'Can', 'Mustafa', 'Ahmet', 'Emre', 'Burak', 'Murat', 'Hasan', 'Kemal', 'Onur', 'Serkan',
           'Yusuf', 'Okan', 'Tolga', 'Cem', 'Barış', 'Kaan', 'Furkan', 'Oğuz', 'Halil', 'Eren', 'Umut', 'Volkan']
SOYADLAR = ['Yılmaz', 'Kaya', 'Demir', 'Şahin', 'Çelik', 'Yıldız', 'Yıldırım', 'Öztürk', 'Aydın', 'Özdemir', 'Arslan',
            'Doğan', 'Kılıç', 'Aslan', 'Çetin', 'Kara', 'Koç', 'Kurt', 'Özkan', 'Şimşek', 'Polat', 'Korkmaz', 'Erdoğan',
            'Güneş', 'Tekin', 'Aksoy', 'Ateş', 'Bulut', 'Gül', 'Ay', 'Ak', 'Tan', 'Öz', 'Erkan', 'Uçar', 'Bozkurt']

ISLEMLER = ['Ölçüm geçmişi incelendi', 'Hasta kaydı görüntülendi', 'Uyarı durumu güncellendi',
            'Uyarı kapatıldı', 'Anomali kaydı incelendi', 'Hastaya kontrol notu eklendi']


def uret(tohum=2026):
    r = random.Random(tohum)
    V = {}
    V['Uzmanlik'] = list(UZMANLIKLAR)

    doktorlar = []
    kullanilan = set()
    for i in range(14):
        while True:
            ad = r.choice(ADLAR_K + ADLAR_E); soyad = r.choice(SOYADLAR)
            if (ad, soyad) not in kullanilan: kullanilan.add((ad, soyad)); break
        uz = UZMANLIKLAR[i % 6][0] if i < 12 else r.choice([1, 2])
        doktorlar.append((10 + i, ad, soyad, uz))
    V['Doktor'] = doktorlar

    hastalar = []
    for h in range(1, 61):
        while True:
            ad = r.choice(ADLAR_K + ADLAR_E); soyad = r.choice(SOYADLAR)
            if (ad, soyad) not in kullanilan: kullanilan.add((ad, soyad)); break
        dt = date(r.randint(1942, 2004), r.randint(1, 12), r.randint(1, 28))
        tel = '05' + str(r.choice([30, 32, 33, 35, 42, 44, 46, 51, 53, 55])) + ''.join(str(r.randint(0, 9)) for _ in range(7)) if r.random() < 0.75 else None
        hastalar.append((h, ad, soyad, dt, tel))
    V['Hasta'] = hastalar

    hd = []
    for h in hastalar:
        k = r.choice([1, 1, 2, 2, 2, 3])
        secilen = r.sample(doktorlar, k)
        for d in secilen:
            at = date(2026, r.randint(8, 11), r.randint(1, 27))
            hd.append((h[0], d[0], at))
    V['HastaDoktor'] = hd
    doktor_of = {}
    for h, d, _ in hd: doktor_of.setdefault(h, []).append(d)

    profil = {}
    for h in hastalar:
        p = {'nabiz': 0, 'seker': 0, 'ates': 0, 'spo2': 0}
        risk = r.random()
        if risk < 0.18: p['nabiz'] = r.choice([1, 1, -1])
        elif risk < 0.34: p['seker'] = 1
        elif risk < 0.44: p['ates'] = 1
        elif risk < 0.52: p['spo2'] = 1
        p['taban'] = {1: r.gauss(0, 6), 2: r.gauss(0, 10), 3: r.gauss(0, 0.15), 4: r.gauss(0, 0.6)}
        profil[h[0]] = p

    r2 = random.Random(tohum + 7)
    kisisel = []
    def ekle_esik(liste, tur, alt, ust, aciklama, adet):
        for hid in liste[:adet]:
            if any(k[0] == hid and k[1] == tur for k in kisisel): continue
            d = r2.choice(doktor_of[hid])
            z = datetime(2026, 11, r2.randint(1, 26), r2.randint(9, 17), r2.randint(0, 59))
            kisisel.append((hid, tur, alt, ust, aciklama, d, z))
    seker = [h[0] for h in hastalar if profil[h[0]]['seker']]
    spo2 = [h[0] for h in hastalar if profil[h[0]]['spo2']]
    ates = [h[0] for h in hastalar if profil[h[0]]['ates']]
    yasli = [h[0] for h in hastalar if h[3].year < 1952 and not profil[h[0]]['nabiz']]
    sporcu = sorted([h[0] for h in hastalar if not any(profil[h[0]][k] for k in ('nabiz', 'seker', 'ates', 'spo2'))],
                    key=lambda x: profil[x]['taban'][1])
    ekle_esik(seker, 2, None, 220, 'Diyabet takibi; üst sınır hekim kararıyla 220 mg/dL', 3)
    ekle_esik(spo2, 4, 88, None, 'Kronik akciğer hastalığı; bazal satürasyon düşük seyrediyor', 2)
    ekle_esik(yasli, 1, None, 110, 'İleri yaş, kalp ritmi takibi; daha sıkı üst sınır', 3)
    ekle_esik(sporcu, 1, 40, None, 'Düzenli spor yapıyor; dinlenik nabız düşük', 2)
    ekle_esik(ates, 3, None, 38.0, 'Bağışıklığı baskılanmış hasta; ateş eşiği düşürüldü', 1)
    kisisel.sort(key=lambda k: (k[0], k[1]))
    V['HastaEsik'] = kisisel
    kis = {(k[0], k[1]): (k[2], k[3]) for k in kisisel}

    olcumler = []
    oid = 1001
    gun_sayisi = (BITIS.date() - BASLANGIC.date()).days + 1
    for h in hastalar:
        hid = h[0]; p = profil[hid]
        atak = set(r.sample(range(gun_sayisi), r.randint(1, 3))) if any(v for k, v in p.items() if k != 'taban') else set()
        for g in range(gun_sayisi):
            gun = BASLANGIC + timedelta(days=g)
            plan = [(1, 8), (1, 14), (1, 21), (2, 8), (3, 9), (4, 10)]
            if r.random() < 0.5: plan.append((2, 19))
            if r.random() < 0.3: plan.append((3, 20))
            for tur, saat in plan:
                zaman = gun + timedelta(hours=saat, minutes=r.randint(0, 50))
                if zaman > BITIS: continue
                if r.random() < 0.07: continue
                t = OLCUM_TURLERI[tur - 1]
                v = r.gauss(t[3] + p['taban'][tur], t[4])
                a = g in atak and r.random() < 0.6
                if tur == 1 and p['nabiz'] and a: v = r.uniform(122, 158) if p['nabiz'] > 0 else r.uniform(36, 44)
                if tur == 2 and p['seker'] and a: v = r.uniform(185, 290)
                if tur == 3 and p['ates'] and a: v = r.uniform(38.6, 39.8)
                if tur == 4 and p['spo2'] and a: v = r.uniform(85, 91.5)
                if tur == 4: v = min(v, 100)
                v = round(v, 1) if tur == 3 else round(v)
                olcumler.append((oid, hid, tur, zaman, v)); oid += 1
    olcumler.sort(key=lambda x: (x[3], x[1]))
    olcumler = [(1001 + i, o[1], o[2], o[3], o[4]) for i, o in enumerate(olcumler)]
    V['SaglikOlcumu'] = olcumler

    def esik_disi(tur, v, hid=None):
        alt, ust = ESIK[tur]
        ka, ku = kis.get((hid, tur), (None, None))
        alt = ka if ka is not None else alt; ust = ku if ku is not None else ust
        return (alt is not None and v < alt) or (ust is not None and v > ust)

    anomaliler = []; aid = 5001
    for o in olcumler:
        oid_, hid, tur, zaman, v = o
        t = OLCUM_TURLERI[tur - 1]
        z = abs(v - (t[3] + profil[hid]['taban'][tur])) / t[4]
        p_ = 0
        if esik_disi(tur, v, hid): p_ = 0.75
        elif z > 2.6: p_ = 0.35
        if p_ and r.random() < p_:
            skor = round(min(0.99, 0.55 + z * 0.07 + r.uniform(0, 0.12)), 4)
            anomaliler.append((aid, oid_, r.choice(['demo-v1', 'demo-v2', 'demo-v2']), skor, zaman + timedelta(minutes=1))); aid += 1
            if r.random() < 0.08:
                anomaliler.append((aid, oid_, 'demo-v2', round(min(0.99, skor - 0.06), 4), zaman + timedelta(minutes=2))); aid += 1
    V['Anomali'] = anomaliler

    uyarilar = []; uid = 9001; loglar = []; lid = 70001
    def durum_sec(zaman):
        yas = (BITIS - zaman).total_seconds() / 3600
        if yas < 30: return r.choice(['Açık', 'Açık', 'Açık', 'İncelendi'])
        if yas < 96: return r.choice(['Açık', 'İncelendi', 'İncelendi', 'Kapandı'])
        return r.choice(['İncelendi', 'Kapandı', 'Kapandı', 'Kapandı'])
    hasta_of_olcum = {o[0]: o[1] for o in olcumler}
    for o in olcumler:
        if esik_disi(o[2], o[4], o[1]):
            uyarilar.append((uid, o[0], None, durum_sec(o[3]), o[3])); uid += 1
    goruldu = set()
    for a in anomaliler:
        if a[3] >= 0.85 and a[1] not in goruldu:
            goruldu.add(a[1])
            uyarilar.append((uid, None, a[0], durum_sec(a[4]), a[4] + timedelta(minutes=1))); uid += 1
    uyarilar.sort(key=lambda u: u[4])
    uyarilar = [(9001 + i,) + u[1:] for i, u in enumerate(uyarilar)]
    V['AcilUyari'] = uyarilar
    anomali_olcum = {a[0]: a[1] for a in anomaliler}
    for u in uyarilar:
        hid = hasta_of_olcum[u[1] if u[1] else anomali_olcum[u[2]]]
        if u[3] != 'Açık':
            d = r.choice(doktor_of[hid])
            loglar.append((lid, hid, d, 'Uyarı kapatıldı' if u[3] == 'Kapandı' else 'Uyarı durumu güncellendi',
                           u[4] + timedelta(minutes=r.randint(15, 300)))); lid += 1
    for _ in range(90):
        h = r.choice(hastalar)[0]; d = r.choice(doktor_of[h])
        z = BASLANGIC + timedelta(minutes=r.randint(0, int((BITIS - BASLANGIC).total_seconds() / 60)))
        loglar.append((lid, h, d, r.choice(ISLEMLER[:2] + ISLEMLER[4:]), z)); lid += 1
    loglar = [x for x in loglar if x[4] <= BITIS]
    loglar.sort(key=lambda x: x[4])
    loglar = [(70001 + i,) + x[1:] for i, x in enumerate(loglar)]
    V['DenetimLogu'] = loglar
    V['OlcumTuru'] = [(t[0], t[1], t[2], t[5], t[6]) for t in OLCUM_TURLERI]
    return V


KOLONLAR = {
    'Uzmanlik': ['UzmanlikID', 'UzmanlikAdi'],
    'Doktor': ['DoktorID', 'Ad', 'Soyad', 'UzmanlikID'],
    'Hasta': ['HastaID', 'Ad', 'Soyad', 'DogumTarihi', 'Telefon'],
    'HastaDoktor': ['HastaID', 'DoktorID', 'AtamaTarihi'],
    'OlcumTuru': ['OlcumTuruID', 'TurAdi', 'Birim', 'AltEsik', 'UstEsik'],
    'HastaEsik': ['HastaID', 'OlcumTuruID', 'AltEsik', 'UstEsik', 'Aciklama', 'BelirleyenDoktorID', 'GuncellemeZamani'],
    'SaglikOlcumu': ['OlcumID', 'HastaID', 'OlcumTuruID', 'OlcumZamani', 'Deger'],
    'Anomali': ['AnomaliID', 'OlcumID', 'ModelSurumu', 'GuvenSkoru', 'TespitZamani'],
    'AcilUyari': ['UyariID', 'OlcumID', 'AnomaliID', 'Durum', 'OlusturmaZamani'],
    'DenetimLogu': ['LogID', 'HastaID', 'DoktorID', 'Islem', 'IslemZamani'],
}
SIRA = ['Uzmanlik', 'Doktor', 'Hasta', 'HastaDoktor', 'OlcumTuru', 'HastaEsik', 'SaglikOlcumu', 'Anomali', 'AcilUyari', 'DenetimLogu']


def lit(v):
    if v is None: return 'NULL'
    if isinstance(v, datetime): return "'" + v.strftime('%Y-%m-%d %H:%M:%S') + "'"
    if isinstance(v, date): return "'" + v.strftime('%Y-%m-%d') + "'"
    if isinstance(v, (int, float)): return repr(v)
    s = str(v).replace("'", "''")
    return "N'" + s + "'"


def insert_ifadeleri(V, parca=500):
    out = []
    for t in SIRA:
        rows = V[t]; cols = ', '.join(KOLONLAR[t])
        tn = 'dbo.' + t
        for i in range(0, len(rows), parca):
            vals = ',\n    '.join('(' + ', '.join(lit(x) for x in row) + ')' for row in rows[i:i + parca])
            out.append(f'INSERT INTO {tn} ({cols})\nVALUES\n    {vals};')
    return out


DDL_MSSQL = [
"""CREATE TABLE dbo.Uzmanlik (
    UzmanlikID INT NOT NULL,
    UzmanlikAdi NVARCHAR(80) NOT NULL CONSTRAINT UQ_Uzmanlik_UzmanlikAdi UNIQUE,
    CONSTRAINT PK_Uzmanlik PRIMARY KEY (UzmanlikID)
)""",
"""CREATE TABLE dbo.Doktor (
    DoktorID INT NOT NULL,
    Ad NVARCHAR(80) NOT NULL,
    Soyad NVARCHAR(50) NOT NULL,
    UzmanlikID INT NOT NULL CONSTRAINT FK_Doktor_Uzmanlik REFERENCES dbo.Uzmanlik(UzmanlikID),
    ParolaHash NVARCHAR(255) NULL,
    CONSTRAINT PK_Doktor PRIMARY KEY (DoktorID)
)""",
"""CREATE TABLE dbo.Hasta (
    HastaID INT NOT NULL,
    Ad NVARCHAR(50) NOT NULL,
    Soyad NVARCHAR(50) NOT NULL,
    DogumTarihi DATE NOT NULL CONSTRAINT CK_Hasta_DogumTarihi CHECK (DogumTarihi <= CONVERT(date, GETDATE())),
    Telefon NVARCHAR(20) NULL,
    CONSTRAINT PK_Hasta PRIMARY KEY (HastaID)
)""",
"""CREATE TABLE dbo.HastaDoktor (
    HastaID INT NOT NULL CONSTRAINT FK_HastaDoktor_Hasta REFERENCES dbo.Hasta(HastaID),
    DoktorID INT NOT NULL CONSTRAINT FK_HastaDoktor_Doktor REFERENCES dbo.Doktor(DoktorID),
    AtamaTarihi DATE NOT NULL CONSTRAINT DF_HastaDoktor_AtamaTarihi DEFAULT (CAST(GETDATE() AS date)),
    CONSTRAINT PK_HastaDoktor PRIMARY KEY (HastaID, DoktorID)
)""",
"""CREATE TABLE dbo.OlcumTuru (
    OlcumTuruID INT NOT NULL,
    TurAdi NVARCHAR(50) NOT NULL CONSTRAINT UQ_OlcumTuru_TurAdi UNIQUE,
    Birim NVARCHAR(20) NOT NULL,
    CONSTRAINT PK_OlcumTuru PRIMARY KEY (OlcumTuruID)
)""",
"""ALTER TABLE dbo.OlcumTuru ADD
    AltEsik DECIMAL(8,2) NULL,
    UstEsik DECIMAL(8,2) NULL""",
"""ALTER TABLE dbo.OlcumTuru ADD CONSTRAINT CK_OlcumTuru_Esik
    CHECK (AltEsik IS NULL OR UstEsik IS NULL OR AltEsik < UstEsik)""",
"""CREATE TABLE dbo.HastaEsik (
    HastaID INT NOT NULL CONSTRAINT FK_HastaEsik_Hasta REFERENCES dbo.Hasta(HastaID),
    OlcumTuruID INT NOT NULL CONSTRAINT FK_HastaEsik_OlcumTuru REFERENCES dbo.OlcumTuru(OlcumTuruID),
    AltEsik DECIMAL(8,2) NULL,
    UstEsik DECIMAL(8,2) NULL,
    Aciklama NVARCHAR(200) NULL,
    BelirleyenDoktorID INT NOT NULL,
    GuncellemeZamani DATETIME2(0) NOT NULL CONSTRAINT DF_HastaEsik_GuncellemeZamani DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_HastaEsik PRIMARY KEY (HastaID, OlcumTuruID),
    CONSTRAINT FK_HastaEsik_HastaDoktor FOREIGN KEY (HastaID, BelirleyenDoktorID) REFERENCES dbo.HastaDoktor(HastaID, DoktorID),
    CONSTRAINT CK_HastaEsik_EnAzBiri CHECK (AltEsik IS NOT NULL OR UstEsik IS NOT NULL),
    CONSTRAINT CK_HastaEsik_Aralik CHECK (AltEsik IS NULL OR UstEsik IS NULL OR AltEsik < UstEsik)
)""",
"""CREATE TABLE dbo.SaglikOlcumu (
    OlcumID BIGINT NOT NULL,
    HastaID INT NOT NULL CONSTRAINT FK_SaglikOlcumu_Hasta REFERENCES dbo.Hasta(HastaID),
    OlcumTuruID INT NOT NULL CONSTRAINT FK_SaglikOlcumu_OlcumTuru REFERENCES dbo.OlcumTuru(OlcumTuruID),
    OlcumZamani DATETIME2(0) NOT NULL CONSTRAINT DF_SaglikOlcumu_OlcumZamani DEFAULT (SYSDATETIME()),
    Deger DECIMAL(12,4) NOT NULL CONSTRAINT CK_SaglikOlcumu_Deger CHECK (Deger > 0),
    CONSTRAINT PK_SaglikOlcumu PRIMARY KEY (OlcumID)
)""",
"""CREATE TABLE dbo.Anomali (
    AnomaliID BIGINT NOT NULL,
    OlcumID BIGINT NOT NULL CONSTRAINT FK_Anomali_SaglikOlcumu REFERENCES dbo.SaglikOlcumu(OlcumID),
    ModelSurumu NVARCHAR(40) NOT NULL,
    GuvenSkoru DECIMAL(5,4) NOT NULL CONSTRAINT CK_Anomali_GuvenSkoru CHECK (GuvenSkoru BETWEEN 0 AND 1),
    TespitZamani DATETIME2(0) NOT NULL CONSTRAINT DF_Anomali_TespitZamani DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_Anomali PRIMARY KEY (AnomaliID)
)""",
"""CREATE TABLE dbo.AcilUyari (
    UyariID BIGINT NOT NULL,
    OlcumID BIGINT NULL CONSTRAINT FK_AcilUyari_SaglikOlcumu REFERENCES dbo.SaglikOlcumu(OlcumID),
    AnomaliID BIGINT NULL CONSTRAINT FK_AcilUyari_Anomali REFERENCES dbo.Anomali(AnomaliID),
    Durum NVARCHAR(20) NOT NULL CONSTRAINT CK_AcilUyari_Durum CHECK (Durum IN (N'Açık', N'İncelendi', N'Kapandı')) CONSTRAINT DF_AcilUyari_Durum DEFAULT (N'Açık'),
    OlusturmaZamani DATETIME2(0) NOT NULL CONSTRAINT DF_AcilUyari_OlusturmaZamani DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_AcilUyari PRIMARY KEY (UyariID),
    CONSTRAINT CK_AcilUyari_Kaynak CHECK ((OlcumID IS NULL AND AnomaliID IS NOT NULL) OR (OlcumID IS NOT NULL AND AnomaliID IS NULL))
)""",
"""CREATE TABLE dbo.DenetimLogu (
    LogID BIGINT NOT NULL,
    HastaID INT NOT NULL CONSTRAINT FK_DenetimLogu_Hasta REFERENCES dbo.Hasta(HastaID),
    DoktorID INT NOT NULL CONSTRAINT FK_DenetimLogu_Doktor REFERENCES dbo.Doktor(DoktorID),
    Islem NVARCHAR(100) NOT NULL,
    IslemZamani DATETIME2(0) NOT NULL CONSTRAINT DF_DenetimLogu_IslemZamani DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_DenetimLogu PRIMARY KEY (LogID)
)""",
"""CREATE INDEX IX_SaglikOlcumu_Hasta_Tur_Zaman ON dbo.SaglikOlcumu (HastaID, OlcumTuruID, OlcumZamani)""",
"""CREATE VIEW dbo.vw_UyariDetay AS
SELECT u.UyariID, u.Durum, u.OlusturmaZamani,
       CASE WHEN u.OlcumID IS NOT NULL THEN N'Eşik aşımı' ELSE N'Model bulgusu' END AS Kaynak,
       u.AnomaliID, a.ModelSurumu, a.GuvenSkoru,
       o.OlcumID, o.OlcumZamani, o.Deger, t.OlcumTuruID, t.TurAdi, t.Birim,
       h.HastaID, h.Ad, h.Soyad
FROM dbo.AcilUyari AS u
LEFT JOIN dbo.Anomali AS a ON a.AnomaliID = u.AnomaliID
JOIN dbo.SaglikOlcumu AS o ON o.OlcumID = COALESCE(u.OlcumID, a.OlcumID)
JOIN dbo.OlcumTuru AS t ON t.OlcumTuruID = o.OlcumTuruID
JOIN dbo.Hasta AS h ON h.HastaID = o.HastaID""",
"""CREATE TRIGGER dbo.TR_SaglikOlcumu_Degistirilemez
ON dbo.SaglikOlcumu
INSTEAD OF UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM deleted)
        THROW 50010, N'Ölçüm kayıtları değiştirilemez veya silinemez; hatalı ölçüm için yeni ölçüm girilir.', 1;
END""",
]


if __name__ == '__main__':
    V = uret()
    for t in SIRA: print(t, len(V[t]))
