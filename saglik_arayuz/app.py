import os, sys, re, math, threading, webbrowser, secrets, getpass, hmac
from datetime import datetime, date, timedelta
from flask import Flask, abort, render_template, request, redirect, url_for, session, g
from werkzeug.security import check_password_hash, generate_password_hash

import veri, analiz
from db import Veritabani, Hata, ayar

SECRET_KEY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.flask_secret_key')


def _load_secret_key(path):
    try:
        with open(path, 'r', encoding='ascii') as f:
            key = f.read().strip()
    except FileNotFoundError:
        key = secrets.token_hex(32)
        try:
            with open(path, 'x', encoding='ascii') as f:
                f.write(key)
        except FileExistsError:
            with open(path, 'r', encoding='ascii') as f:
                key = f.read().strip()
    if not key:
        raise RuntimeError('Flask gizli anahtarı boş; .flask_secret_key dosyasını kontrol edin.')
    return key


app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY') or _load_secret_key(SECRET_KEY_FILE)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
DB = None

TUR_RENK = {1: '#8b6cc1', 2: '#c46aa6', 3: '#5b8fd6', 4: '#3fa69a'}

KISIT_ACIKLAMA = {
    'PK_HastaDoktor': 'HastaDoktor tablosunda (HastaID, DoktorID) birlikte birincil anahtardır. Aynı hasta aynı doktora ikinci kez atanamaz.',
    'PK_Hasta': 'HastaID birincil anahtardır; aynı numarayla ikinci bir hasta eklenemez.',
    'PK_SaglikOlcumu': 'OlcumID birincil anahtardır; aynı numarayla ikinci bir ölçüm eklenemez.',
    'FK_Doktor_Uzmanlik': 'Doktorun UzmanlikID değeri Uzmanlik tablosunda bulunmalıdır.',
    'FK_HastaDoktor_Hasta': 'Atamadaki hasta, Hasta tablosunda bulunmalıdır.',
    'FK_HastaDoktor_Doktor': 'Atamadaki doktor, Doktor tablosunda bulunmalıdır.',
    'FK_SaglikOlcumu_Hasta': 'Ölçümü olan bir hasta silinemez; ölçümler hastaya yabancı anahtarla bağlıdır.',
    'FK_SaglikOlcumu_OlcumTuru': 'Ölçümün türü OlcumTuru tablosunda bulunmalıdır.',
    'FK_Anomali_SaglikOlcumu': 'Anomali kaydı var olan bir ölçüme bağlanmalıdır.',
    'FK_AcilUyari_SaglikOlcumu': 'Uyarının bağlandığı ölçüm var olmalıdır.',
    'FK_AcilUyari_Anomali': 'Uyarının bağlandığı anomali var olmalıdır.',
    'UQ_Uzmanlik_UzmanlikAdi': 'Uzmanlık adları benzersizdir; aynı ad ikinci kez eklenemez.',
    'UQ_OlcumTuru_TurAdi': 'Ölçüm türü adları benzersizdir.',
    'CK_Hasta_DogumTarihi': 'Doğum tarihi bugünden sonraki bir tarih olamaz.',
    'CK_SaglikOlcumu_Deger': 'Ölçüm değeri 0’dan büyük olmalıdır.',
    'CK_Anomali_GuvenSkoru': 'Güven skoru 0 ile 1 arasında olmalıdır.',
    'CK_AcilUyari_Durum': 'Uyarı durumu yalnızca Açık, İncelendi veya Kapandı olabilir.',
    'CK_AcilUyari_Kaynak': 'Uyarı ya bir ölçüme ya da bir anomaliye bağlanır; ikisi birden dolu veya ikisi birden boş olamaz.',
    'PK_HastaEsik': 'Bir hastanın her ölçüm türü için en fazla bir kişisel eşiği olabilir; (HastaID, OlcumTuruID) birincil anahtardır.',
    'FK_HastaEsik_HastaDoktor': 'Kişisel eşiği yalnızca hastayı takip eden doktor belirleyebilir: (HastaID, BelirleyenDoktorID) çifti HastaDoktor tablosunda bulunmalıdır. '
                                'Aynı sebeple eşik tanımlamış bir doktorun ataması, eşik kaldırılmadan silinemez.',
    'CK_HastaEsik_Aralik': 'Alt eşik üst eşikten küçük olmalıdır.',
    'CK_HastaEsik_EnAzBiri': 'Kişisel eşikte alt ya da üst sınırdan en az biri girilmelidir.',
    'CK_OlcumTuru_Esik': 'Ölçüm türünün alt eşiği üst eşiğinden küçük olmalıdır.',
    'FK_HastaEsik_Hasta': 'Kişisel eşik var olan bir hastaya bağlanmalıdır.',
    'FK_HastaEsik_OlcumTuru': 'Kişisel eşiğin ölçüm türü OlcumTuru tablosunda bulunmalıdır.',
    'FK_DenetimLogu_Hasta': 'Denetim kaydı var olan bir hastaya bağlanmalıdır.',
    'FK_DenetimLogu_Doktor': 'Denetim kaydı var olan bir doktora bağlanmalıdır.',
}

SILME_ACIKLAMA = {
    'FK_HastaDoktor_Hasta': 'Hastanın doktor atamaları var; atamalar hastaya yabancı anahtarla bağlı olduğu için hasta silinemez.',
    'FK_SaglikOlcumu_Hasta': KISIT_ACIKLAMA['FK_SaglikOlcumu_Hasta'],
    'FK_DenetimLogu_Hasta': 'Hastanın denetim kayıtları var. Denetim kayıtları silinmediği için bu hasta da silinemez.',
    'FK_HastaEsik_Hasta': 'Hastanın kişisel eşikleri var; önce eşiklerin kaldırılması gerekir.',
}

DURUMLAR = ('Açık', 'İncelendi', 'Kapandı')
FIZIKSEL_SINIR = {1: 300, 2: 1000, 3: 45, 4: 100}
TELEFON_RE = re.compile(r'^[0-9+() -]{7,20}$')
SAHTE_HASH = generate_password_hash(secrets.token_hex(16))


class GirisHatasi(ValueError):
    pass


def tamsayi(v, varsayilan=None):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return varsayilan


def ondalik(v, ad):
    s = str(v or '').strip().replace(',', '.')
    if not s:
        return None
    try:
        x = float(s)
    except ValueError:
        raise GirisHatasi(f'{ad} için sayı girilmelidir.')
    if not math.isfinite(x):
        raise GirisHatasi(f'{ad} için geçerli bir sayı girilmelidir.')
    return x


def tarih_coz(v, bicimler):
    for b in bicimler:
        try:
            return datetime.strptime(str(v).strip(), b)
        except ValueError:
            pass
    return None


def guvenli_geri(adres, varsayilan):
    if adres and adres.startswith('/') and not adres.startswith('//') and '\\' not in adres:
        return adres
    return varsayilan


def reddet(mesaj):
    session['son'] = {'ok': False, 'mesaj': mesaj}


def dt(v):
    if v is None or v == '': return None
    if isinstance(v, datetime): return v
    if isinstance(v, date): return datetime(v.year, v.month, v.day)
    s = str(v).replace('T', ' ')
    for f in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d'):
        try: return datetime.strptime(s[:19], f)
        except ValueError: pass
    return None


@app.template_filter('tarih')
def f_tarih(v, saat=True):
    d = dt(v)
    if not d: return '—'
    return d.strftime('%d.%m.%Y %H:%M') if saat else d.strftime('%d.%m.%Y')


@app.template_filter('sayi')
def f_sayi(v, basamak=None):
    if v is None: return '—'
    x = float(v)
    if basamak is None: basamak = 0 if x == int(x) else 1
    s = f'{x:,.{basamak}f}'
    return s.replace(',', 'X').replace('.', ',').replace('X', '.')


@app.template_filter('hucre')
def f_hucre(v):
    x = float(v)
    if x == int(x): return str(int(x))
    return f'{x:.3f}'.rstrip('0').replace('.', ',')


def yas(v):
    d = dt(v)
    if not d: return None
    b = date.today()
    return b.year - d.year - ((b.month, b.day) < (d.month, d.day))


def esikler():
    if 'esik' not in g:
        f = lambda v: None if v is None else float(v)
        genel = {r['OlcumTuruID']: (f(r['AltEsik']), f(r['UstEsik'])) for r in DB.q('SELECT OlcumTuruID, AltEsik, UstEsik FROM OlcumTuru')}
        kis = {(r['HastaID'], r['OlcumTuruID']): (f(r['AltEsik']), f(r['UstEsik'])) for r in DB.q(
            'SELECT HastaID, OlcumTuruID, AltEsik, UstEsik FROM HastaEsik WHERE ' + hasta_kapsami())}
        g.esik = (genel, kis)
    return g.esik


def etkin_esik(tur, hid=None):
    genel, kis = esikler()
    alt, ust = genel.get(int(tur), (None, None))
    ka, ku = kis.get((hid, int(tur)), (None, None)) if hid is not None else (None, None)
    return (ka if ka is not None else alt, ku if ku is not None else ust)


def esik_disi(tur, v, hid=None):
    alt, ust = etkin_esik(tur, hid); v = float(v)
    return (alt is not None and v < alt) or (ust is not None and v > ust)


def calistir(adimlar, basari, silme=False):
    try:
        DB.islem(adimlar)
        session['son'] = {'ok': True, 'mesaj': basari}
        return True
    except Hata as e:
        aciklama = (SILME_ACIKLAMA.get(e.kisit or '') if silme else None) or KISIT_ACIKLAMA.get(e.kisit or '', '')
        yabanci = 'FOREIGN KEY' in e.mesaj or 'REFERENCE' in e.mesaj
        if not aciklama and silme and yabanci:
            aciklama = 'Hastanın atamaları, ölçümleri veya denetim kayıtları olduğu için kayıt silinemez; bu kayıtlar hastaya yabancı anahtarla bağlıdır.'
        if not aciklama and yabanci:
            aciklama = 'Bu kayda başka tablolardaki kayıtlar yabancı anahtarla bağlı (ör. ölçümler, doktor atamaları); önce onların silinmesi gerekir.'
        session['son'] = {'ok': False, 'mesaj': e.mesaj, 'kisit': e.kisit, 'aciklama': aciklama}
        return False


def aktif_doktor():
    d = session.get('doktor_id')
    return int(d) if d is not None else None


def csrf_token():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_urlsafe(32)
    return session['_csrf_token']


def parola_oturum_imzasi(parola_hash):
    key = app.secret_key.encode() if isinstance(app.secret_key, str) else app.secret_key
    return hmac.digest(key, parola_hash.encode(), 'sha256').hex()


@app.before_request
def guvenlik_kontrolleri():
    if app.config['SESSION_COOKIE_SECURE'] and not request.is_secure:
        abort(400, description='HTTPS bağlantısı gereklidir.')
    if request.endpoint not in ('giris', 'static'):
        doktor = aktif_doktor()
        parola_hash = DB.val('SELECT ParolaHash FROM Doktor WHERE DoktorID = ?', doktor) if doktor else None
        if not parola_hash or not secrets.compare_digest(session.get('parola_imzasi', ''), parola_oturum_imzasi(parola_hash)):
            session.clear()
            return redirect(url_for('giris'))
        try:
            DB.doktor_bagla(doktor)
        except Hata as e:
            abort(503, description=e.mesaj)
    if request.method == 'POST':
        beklenen = session.get('_csrf_token', '')
        gelen = request.form.get('csrf_token', '')
        if not beklenen or not secrets.compare_digest(beklenen, gelen):
            if request.endpoint == 'giris':
                session.clear()
                return render_template(
                    'giris.html',
                    uyari='Oturum yenilendi. Güvenlik anahtarı eski olduğu için giriş yapılmadı; lütfen tekrar deneyin.',
                ), 400
            return render_template('csrf_hatasi.html'), 400


@app.context_processor
def csrf_context():
    return {'csrf_token': csrf_token}


@app.after_request
def giris_onbellek_kontrolu(response):
    if request.endpoint in ('giris', 'parola_degistir'):
        response.cache_control.no_store = True
    return response


def giris_sayacini_sifirla(doktor_id):
    try:
        DB.q("IF OBJECT_ID(N'dbo.GirisSayaciniSifirla', N'P') IS NOT NULL EXEC dbo.GirisSayaciniSifirla ?",
             doktor_id, kaydet=True, ortak=True)
    except Hata:
        pass


def giris_hakki_var(doktor_id):
    izin = DB.q('EXEC dbo.GirisHakkiAyir ?, ?', request.remote_addr or 'bilinmiyor', doktor_id, kaydet=True, ortak=True)
    return bool(izin[0]['Izin'])


@app.route('/giris', methods=['GET', 'POST'])
def giris():
    hata = None
    if request.method == 'POST':
        try:
            doktor_id = int(request.form.get('doktor_id', ''))
        except ValueError:
            doktor_id = 0
        if not 0 < doktor_id <= 2147483647:
            doktor_id = 0
        if not giris_hakki_var(doktor_id):
            return render_template('giris.html', hata='Çok fazla giriş denemesi. Birkaç dakika sonra tekrar deneyin.'), 429, {'Retry-After': '600'}
        doktor = DB.one('SELECT DoktorID, ParolaHash FROM Doktor WHERE DoktorID = ?', doktor_id) if doktor_id else None
        parola = request.form.get('parola', '')
        hash_ = doktor['ParolaHash'] if doktor and doktor['ParolaHash'] else SAHTE_HASH
        dogru = len(parola) <= 128 and check_password_hash(hash_, parola)
        if doktor and doktor['ParolaHash'] and dogru:
            session.clear()
            session['doktor_id'] = doktor_id
            session['_csrf_token'] = secrets.token_urlsafe(32)
            session['parola_imzasi'] = parola_oturum_imzasi(doktor['ParolaHash'])
            giris_sayacini_sifirla(doktor_id)
            return redirect(url_for('panel'))
        hata = 'Doktor numarası veya parola hatalı; hesap henüz etkinleştirilmemiş olabilir.'
    return render_template('giris.html', hata=hata)


@app.route('/parola', methods=['GET', 'POST'])
def parola_degistir():
    hata = None
    if request.method == 'POST':
        doktor = aktif_doktor()
        if not giris_hakki_var(doktor):
            return render_template('parola.html', hata='Çok fazla deneme. Birkaç dakika sonra tekrar deneyin.'), 429, {'Retry-After': '600'}
        eski = request.form.get('eski_parola', '')
        yeni = request.form.get('yeni_parola', '')
        kayit = DB.val('SELECT ParolaHash FROM Doktor WHERE DoktorID = ?', doktor, ortak=True)
        if not 12 <= len(yeni) <= 128 or yeni != request.form.get('parola_tekrar') or yeni == eski:
            hata = 'Yeni ve farklı bir parola seçin. Parola 12–128 karakter olmalı ve tekrar alanıyla eşleşmeli.'
        elif not kayit or len(eski) > 128 or not check_password_hash(kayit, eski):
            hata = 'Mevcut parola hatalı.'
        else:
            anahtar = os.environ.get('VTYS_PASSWORD_CHANGE_TOKEN') or ayar('parola_yazma_anahtari')
            if not anahtar:
                abort(503, description='Parola yönetimi yapılandırılmamış.')
            sonuc = DB.q('EXEC dbo.DoktorParolasiDegistir ?, ?, ?, ?', doktor, kayit,
                         generate_password_hash(yeni), anahtar, kaydet=True, ortak=True)
            if sonuc[0]['Degisen'] != 1:
                hata = 'Parola değişti. Yeniden giriş yapıp tekrar deneyin.'
        if not hata:
            session.clear()
            return redirect(url_for('giris'))
    return render_template('parola.html', hata=hata)


@app.route('/cikis', methods=['POST'])
def cikis():
    session.clear()
    return redirect(url_for('giris'))


def hasta_erisimini_dogrula(hasta_id):
    var = DB.val('SELECT COUNT(*) AS n FROM HastaDoktor WHERE HastaID = ? AND DoktorID = ?',
                 hasta_id, aktif_doktor())
    if not var:
        abort(404)


def hasta_doktorlari(hid):
    if getattr(DB, 'doktor_rls', False):
        return DB.q('EXEC guvenlik.HastaAtamalariniOku ?', hid)
    return DB.q("""SELECT d.DoktorID, d.Ad, d.Soyad, u.UzmanlikAdi, x.AtamaTarihi FROM HastaDoktor x
        JOIN Doktor d ON d.DoktorID = x.DoktorID JOIN Uzmanlik u ON u.UzmanlikID = d.UzmanlikID
        WHERE x.HastaID = ? ORDER BY x.AtamaTarihi""", hid)


def hasta_kapsami(kolon='HastaID'):
    return f'{kolon} IN (SELECT HastaID FROM HastaDoktor WHERE DoktorID = {aktif_doktor()})'


def tablo_sayilari():
    kapsam = hasta_kapsami()
    sorgular = {
        'Uzmanlik': 'SELECT COUNT(*) AS n FROM Uzmanlik',
        'Doktor': 'SELECT COUNT(DoktorID) AS n FROM Doktor',
        'Hasta': 'SELECT COUNT(*) AS n FROM Hasta WHERE ' + kapsam,
        'HastaDoktor': 'SELECT COUNT(*) AS n FROM HastaDoktor WHERE DoktorID = ?',
        'OlcumTuru': 'SELECT COUNT(*) AS n FROM OlcumTuru',
        'HastaEsik': 'SELECT COUNT(*) AS n FROM HastaEsik WHERE ' + kapsam,
        'SaglikOlcumu': 'SELECT COUNT(*) AS n FROM SaglikOlcumu o WHERE ' + hasta_kapsami('o.HastaID'),
        'Anomali': 'SELECT COUNT(*) AS n FROM Anomali a JOIN SaglikOlcumu o ON o.OlcumID = a.OlcumID WHERE ' + hasta_kapsami('o.HastaID'),
        'AcilUyari': 'SELECT COUNT(*) AS n FROM vw_UyariDetay v WHERE ' + hasta_kapsami('v.HastaID'),
        'DenetimLogu': 'SELECT COUNT(*) AS n FROM DenetimLogu WHERE DoktorID = ?',
    }
    return {t: DB.val(sorgular[t], aktif_doktor()) if '?' in sorgular[t] else DB.val(sorgular[t])
            for t in veri.SIRA}


@app.context_processor
def ortak():
    did = aktif_doktor()
    if did is None:
        return {}
    doktor = DB.one('SELECT Ad, Soyad FROM Doktor WHERE DoktorID = ?', did)
    acik = DB.val('SELECT COUNT(*) AS n FROM vw_UyariDetay v WHERE v.Durum = ? AND ' +
                  hasta_kapsami('v.HastaID'), 'Açık')
    return {'DBAD': DB.ad,
            'AKTIF_DOKTOR': did, 'AKTIF_DOKTOR_ADI': doktor, 'ACIK_UYARI': acik, 'islem_sonucu': session.pop('son', None),
            'TUR_RENK': TUR_RENK, 'yas': yas, 'ESIK_FN': esik_disi, 'ESIKLER': esikler()[0]}


UYARI_SQL = """
SELECT u.UyariID, u.Durum, u.OlusturmaZamani, u.OlcumID AS UyariOlcumID, u.AnomaliID,
       a.GuvenSkoru, a.ModelSurumu, o.OlcumID, o.Deger, o.OlcumZamani, t.OlcumTuruID, t.TurAdi, t.Birim,
       h.HastaID, h.Ad, h.Soyad
FROM AcilUyari u
LEFT JOIN Anomali a ON a.AnomaliID = u.AnomaliID
JOIN SaglikOlcumu o ON o.OlcumID = COALESCE(u.OlcumID, a.OlcumID)
JOIN OlcumTuru t ON t.OlcumTuruID = o.OlcumTuruID
JOIN Hasta h ON h.HastaID = o.HastaID"""


@app.route('/')
def panel():
    sayilar = tablo_sayilari()
    kapsam = hasta_kapsami('h.HastaID')
    durum = {r['Durum']: r['n'] for r in DB.q(
        'SELECT v.Durum, COUNT(*) AS n FROM vw_UyariDetay v WHERE ' + hasta_kapsami('v.HastaID') +
        ' GROUP BY v.Durum')}
    turler = DB.q('SELECT t.OlcumTuruID, t.TurAdi, t.Birim, COUNT(o.OlcumID) AS n FROM OlcumTuru t '
                  'LEFT JOIN SaglikOlcumu o ON o.OlcumTuruID = t.OlcumTuruID AND ' + hasta_kapsami('o.HastaID') +
                  ' GROUP BY t.OlcumTuruID, t.TurAdi, t.Birim ORDER BY t.OlcumTuruID')
    gun = {}
    for r in DB.q(UYARI_SQL + f' WHERE {kapsam}'):
        g = dt(r['OlusturmaZamani']).date()
        k = 'esik' if r['UyariOlcumID'] is not None else 'model'
        gun.setdefault(g, {'esik': 0, 'model': 0})[k] += 1
    if gun:
        g0, g1 = min(gun), max(gun)
        gunler = [(g0 + timedelta(days=i)) for i in range((g1 - g0).days + 1)]
    else:
        gunler = []
    gunluk = [(g, gun.get(g, {'esik': 0, 'model': 0})) for g in gunler]
    skorlar = [float(r['GuvenSkoru']) for r in DB.q(
        'SELECT a.GuvenSkoru FROM Anomali a JOIN SaglikOlcumu o ON o.OlcumID = a.OlcumID WHERE ' + hasta_kapsami('o.HastaID'))]
    hist = [0] * 9
    for s in skorlar: hist[min(8, max(0, int((s - 0.55) / 0.05)))] += 1
    son = DB.q(UYARI_SQL + f' WHERE {kapsam} ORDER BY u.OlusturmaZamani DESC, u.UyariID DESC' + DB.sayfa(8))
    riskli = DB.q("""SELECT h.HastaID, h.Ad, h.Soyad, COUNT(*) AS n FROM AcilUyari u
        LEFT JOIN Anomali a ON a.AnomaliID = u.AnomaliID
        JOIN SaglikOlcumu o ON o.OlcumID = COALESCE(u.OlcumID, a.OlcumID)
        JOIN Hasta h ON h.HastaID = o.HastaID
        WHERE u.Durum = ? AND """ + kapsam + """ GROUP BY h.HastaID, h.Ad, h.Soyad ORDER BY COUNT(*) DESC, h.HastaID""" + DB.sayfa(6), 'Açık')
    gmax = max([v['esik'] + v['model'] for _, v in gunluk] + [1])
    did = aktif_doktor()
    benim = DB.q("""SELECT h.HastaID, h.Ad, h.Soyad,
        (SELECT COUNT(*) FROM vw_UyariDetay v WHERE v.HastaID = h.HastaID AND v.Durum = ?) AS Acik,
        (SELECT COUNT(*) FROM HastaEsik e WHERE e.HastaID = h.HastaID) AS KisiselEsik
        FROM HastaDoktor x JOIN Hasta h ON h.HastaID = x.HastaID
        WHERE x.DoktorID = ? ORDER BY Acik DESC, h.Ad""", 'Açık', did)
    return render_template('panel.html', sayilar=sayilar, durum=durum, turler=turler, gunluk=gunluk, gmax=gmax,
                           hist=hist, son=son, riskli=riskli, benim=benim)


@app.route('/hastalar')
def hastalar():
    q = request.args.get('q', '').strip()
    sql = """SELECT h.HastaID, h.Ad, h.Soyad, h.DogumTarihi, h.Telefon,
        (SELECT COUNT(*) FROM HastaDoktor x WHERE x.HastaID = h.HastaID) AS DoktorSayisi,
        (SELECT COUNT(*) FROM SaglikOlcumu o WHERE o.HastaID = h.HastaID) AS OlcumSayisi,
        (SELECT COUNT(*) FROM AcilUyari u LEFT JOIN Anomali a ON a.AnomaliID = u.AnomaliID
            JOIN SaglikOlcumu o ON o.OlcumID = COALESCE(u.OlcumID, a.OlcumID)
            WHERE o.HastaID = h.HastaID AND u.Durum = ?) AS AcikUyari
        FROM Hasta h WHERE EXISTS (SELECT 1 FROM HastaDoktor mine WHERE mine.HastaID = h.HastaID AND mine.DoktorID = ?)"""
    p = ['Açık', aktif_doktor()]
    if q:
        sql += ' AND (h.Ad LIKE ? OR h.Soyad LIKE ?)'; p += [f'%{q}%', f'%{q}%']
    rows = DB.q(sql + ' ORDER BY h.HastaID', *p)
    if getattr(DB, 'doktor_rls', False):
        for r in rows:
            r['DoktorSayisi'] = len(hasta_doktorlari(r['HastaID']))
    return render_template('hastalar.html', rows=rows, q=q, bugun=date.today().isoformat())


@app.route('/hasta-ekle', methods=['POST'])
def hasta_ekle():
    f = request.form
    tel = f.get('telefon', '').strip() or None
    ad, soyad = f.get('ad', '').strip(), f.get('soyad', '').strip()
    dogum = tarih_coz(f.get('dogum', ''), ('%Y-%m-%d',))
    hata = None
    if not ad or not soyad:
        hata = 'Ad ve soyad boş bırakılamaz.'
    elif len(ad) > 50 or len(soyad) > 50:
        hata = 'Ad ve soyad en fazla 50 karakter olabilir.'
    elif dogum is None:
        hata = 'Doğum tarihi geçerli bir tarih olmalıdır.'
    elif dogum.year < 1900:
        hata = 'Doğum tarihi 1900 yılından önce olamaz.'
    elif tel and not TELEFON_RE.match(tel):
        hata = 'Telefon en fazla 20 karakter olmalı; yalnızca rakam, boşluk ve + ( ) - içerebilir.'
    if hata:
        reddet(hata)
        return redirect(url_for('hastalar'))
    if getattr(DB, 'doktor_rls', False):
        sorgu = 'EXEC guvenlik.HastaOlustur ?, ?, ?, ?'
        degerler = (ad, soyad, dogum.date(), tel)
        try:
            yeni = DB.q(sorgu, *degerler, kaydet=True)[0]['HastaID']
        except Hata as e:
            session['son'] = {'ok': False, 'mesaj': e.mesaj}
            return redirect(url_for('hastalar'))
        session['son'] = {'ok': True, 'mesaj': f'{yeni} numaralı hasta eklendi.'}
        return redirect(url_for('hasta', hid=yeni))
    yeni = DB.sonraki('Hasta', 'HastaID')
    ok = calistir([('INSERT INTO Hasta (HastaID, Ad, Soyad, DogumTarihi, Telefon) VALUES (?, ?, ?, ?, ?)',
                    (yeni, ad, soyad, dogum.date(), tel)),
                   ('INSERT INTO HastaDoktor (HastaID, DoktorID) VALUES (?, ?)', (yeni, aktif_doktor()))],
                  f'{yeni} numaralı hasta eklendi.')
    return redirect(url_for('hasta', hid=yeni) if ok else url_for('hastalar'))


@app.route('/hasta/<int:hid>')
def hasta(hid):
    hasta_erisimini_dogrula(hid)
    h = DB.one('SELECT * FROM Hasta WHERE HastaID = ?', hid)
    if not h: return redirect(url_for('hastalar'))
    did = aktif_doktor()
    takipte = True
    goruldu = session.get('goruldu', [])
    if did and hid not in goruldu and not session.get('son'):
        try:
            DB.islem([('INSERT INTO DenetimLogu (LogID, HastaID, DoktorID, Islem, IslemZamani) VALUES (?, ?, ?, ?, ?)',
                       (DB.sonraki('DenetimLogu', 'LogID'), hid, did, 'Hasta kaydı görüntülendi', datetime.now().replace(microsecond=0)))])
            session['goruldu'] = goruldu + [hid]
        except Hata:
            pass
    doks = hasta_doktorlari(hid)
    turler = DB.q('SELECT * FROM OlcumTuru ORDER BY OlcumTuruID')
    tur = tamsayi(request.args.get('tur', 1), 1)
    seri = DB.q('SELECT OlcumID, OlcumZamani, Deger FROM SaglikOlcumu WHERE HastaID = ? AND OlcumTuruID = ? ORDER BY OlcumZamani', hid, tur)
    anomali_olcum = {r['OlcumID'] for r in DB.q('SELECT a.OlcumID FROM Anomali a JOIN SaglikOlcumu o ON o.OlcumID = a.OlcumID WHERE o.HastaID = ?', hid)}
    kisisel = {r['OlcumTuruID']: r for r in DB.q("""SELECT e.OlcumTuruID, e.AltEsik, e.UstEsik, e.Aciklama, e.GuncellemeZamani,
        d.DoktorID, d.Ad, d.Soyad FROM HastaEsik e JOIN Doktor d ON d.DoktorID = e.BelirleyenDoktorID WHERE e.HastaID = ?""", hid)}
    k = kisisel.get(tur)
    grafik = cizgi_grafik(seri, tur, anomali_olcum, etkin_esik(tur, hid),
                          (bool(k) and k['AltEsik'] is not None, bool(k) and k['UstEsik'] is not None), hid)
    olcumler = DB.q("""SELECT o.OlcumID, o.OlcumZamani, o.Deger, t.OlcumTuruID, t.TurAdi, t.Birim FROM SaglikOlcumu o
        JOIN OlcumTuru t ON t.OlcumTuruID = o.OlcumTuruID WHERE o.HastaID = ? ORDER BY o.OlcumZamani DESC""" + DB.sayfa(12), hid)
    uyarilar = DB.q(UYARI_SQL + ' WHERE h.HastaID = ? ORDER BY u.OlusturmaZamani DESC', hid)
    loglar = DB.q("""SELECT l.LogID, l.Islem, l.IslemZamani, d.Ad, d.Soyad FROM DenetimLogu l JOIN Doktor d ON d.DoktorID = l.DoktorID
        WHERE l.HastaID = ? ORDER BY l.IslemZamani DESC, l.LogID DESC""" + DB.sayfa(10), hid)
    tum = DB.q("""SELECT d.DoktorID, d.Ad, d.Soyad, u.UzmanlikAdi FROM Doktor d JOIN Uzmanlik u ON u.UzmanlikID = d.UzmanlikID
        ORDER BY d.Ad, d.Soyad""")
    ozet = DB.q("""SELECT t.OlcumTuruID, t.TurAdi, t.Birim, COUNT(*) AS n, AVG(CAST(o.Deger AS FLOAT)) AS ort,
        MIN(o.Deger) AS enk, MAX(o.Deger) AS enb FROM SaglikOlcumu o JOIN OlcumTuru t ON t.OlcumTuruID = o.OlcumTuruID
        WHERE o.HastaID = ? GROUP BY t.OlcumTuruID, t.TurAdi, t.Birim ORDER BY t.OlcumTuruID""", hid)
    sayi = sum(r['n'] for r in ozet)
    return render_template('hasta.html', h=h, doks=doks, turler=turler, tur=tur, grafik=grafik, olcumler=olcumler,
                           uyarilar=uyarilar, loglar=loglar, tum_doktorlar=tum, olcum_sayisi=sayi, kisisel=kisisel,
                           takipte=takipte, ozet=ozet, genel=esikler()[0])


@app.route('/hasta/<int:hid>/esik', methods=['POST'])
def esik_kaydet(hid):
    hasta_erisimini_dogrula(hid)
    f = request.form; tur = tamsayi(f.get('tur')); did = aktif_doktor()
    tur_adi = DB.val('SELECT TurAdi FROM OlcumTuru WHERE OlcumTuruID = ?', tur) if tur is not None else None
    if not tur_adi:
        reddet('Geçerli bir ölçüm türü seçilmelidir.')
        return redirect(url_for('hasta', hid=hid))
    lid = DB.sonraki('DenetimLogu', 'LogID'); simdi = datetime.now().replace(microsecond=0)
    if f.get('islem') == 'sil':
        calistir([('DELETE FROM HastaEsik WHERE HastaID = ? AND OlcumTuruID = ?', (hid, tur)),
                  ('INSERT INTO DenetimLogu (LogID, HastaID, DoktorID, Islem) VALUES (?, ?, ?, ?)', (lid, hid, did, f'Kişisel eşik kaldırıldı: {tur_adi}'))],
                 f'{tur_adi} için kişisel eşik kaldırıldı; bundan sonra genel eşik kullanılacak.')
        return redirect(url_for('hasta', hid=hid, tur=tur))
    try:
        alt, ust = ondalik(f.get('alt'), 'Alt eşik'), ondalik(f.get('ust'), 'Üst eşik')
        if any(v is not None and v <= 0 for v in (alt, ust)):
            raise GirisHatasi('Eşik değerleri 0’dan büyük olmalıdır.')
        if alt is None or ust is None:
            g_alt, g_ust = esikler()[0].get(tur, (None, None))
            e_alt = alt if alt is not None else g_alt
            e_ust = ust if ust is not None else g_ust
            if e_alt is not None and e_ust is not None and e_alt >= e_ust:
                raise GirisHatasi(f'Girilen sınır genel eşikle birleşince geçerli bir aralık kalmıyor (alt {f_sayi(e_alt)}, üst {f_sayi(e_ust)}). '
                                  'Bu durumda her ölçüm uyarı üretirdi; iki sınırı birlikte girin.')
    except GirisHatasi as e:
        reddet(str(e))
        return redirect(url_for('hasta', hid=hid, tur=tur))
    acik = f.get('aciklama', '').strip()[:200] or None
    var = DB.val('SELECT COUNT(*) AS n FROM HastaEsik WHERE HastaID = ? AND OlcumTuruID = ?', hid, tur)
    if var:
        adim = ('UPDATE HastaEsik SET AltEsik = ?, UstEsik = ?, Aciklama = ?, BelirleyenDoktorID = ?, GuncellemeZamani = ? '
                'WHERE HastaID = ? AND OlcumTuruID = ?', (alt, ust, acik, did, simdi, hid, tur))
    else:
        adim = ('INSERT INTO HastaEsik (HastaID, OlcumTuruID, AltEsik, UstEsik, Aciklama, BelirleyenDoktorID) VALUES (?, ?, ?, ?, ?, ?)',
                (hid, tur, alt, ust, acik, did))
    calistir([adim, ('INSERT INTO DenetimLogu (LogID, HastaID, DoktorID, Islem) VALUES (?, ?, ?, ?)', (lid, hid, did, f'Kişisel eşik belirlendi: {tur_adi}'))],
             f'{tur_adi} için kişisel eşik kaydedildi. Bu hastanın yeni ölçümleri artık bu eşiğe göre değerlendirilecek.')
    return redirect(url_for('hasta', hid=hid, tur=tur))


@app.route('/hasta/<int:hid>/ata', methods=['POST'])
def ata(hid):
    hasta_erisimini_dogrula(hid)
    did = tamsayi(request.form.get('doktor'))
    if did is None:
        reddet('Atanacak doktor seçilmelidir.')
        return redirect(url_for('hasta', hid=hid))
    adim = ('EXEC guvenlik.HastaAtamasiniDegistir ?, ?, ?', (hid, did, 0)) if getattr(DB, 'doktor_rls', False) else (
        'INSERT INTO HastaDoktor (HastaID, DoktorID) VALUES (?, ?)', (hid, did))
    calistir([adim],
             f'Hasta {did} numaralı doktora atandı. AtamaTarihi verilmediği için DEFAULT kısıtı bugünün tarihini yazdı.')
    return redirect(url_for('hasta', hid=hid))


@app.route('/hasta/<int:hid>/atama-sil/<int:did>', methods=['POST'])
def atama_sil(hid, did):
    hasta_erisimini_dogrula(hid)
    if did == aktif_doktor():
        abort(403)
    adim = ('EXEC guvenlik.HastaAtamasiniDegistir ?, ?, ?', (hid, did, 1)) if getattr(DB, 'doktor_rls', False) else (
        'DELETE FROM HastaDoktor WHERE HastaID = ? AND DoktorID = ?', (hid, did))
    calistir([adim],
             f'{did} numaralı doktorla atama silindi. Hasta ve doktor kayıtları silinmedi.')
    return redirect(url_for('hasta', hid=hid))


@app.route('/hasta/<int:hid>/telefon', methods=['POST'])
def telefon(hid):
    hasta_erisimini_dogrula(hid)
    tel = request.form.get('telefon', '').strip() or None
    if tel and not TELEFON_RE.match(tel):
        reddet('Telefon en fazla 20 karakter olmalı; yalnızca rakam, boşluk ve + ( ) - içerebilir.')
        return redirect(url_for('hasta', hid=hid))
    calistir([('UPDATE Hasta SET Telefon = ? WHERE HastaID = ?', (tel, hid))], 'Telefon numarası güncellendi.')
    return redirect(url_for('hasta', hid=hid))


@app.route('/hasta/<int:hid>/sil', methods=['POST'])
def hasta_sil(hid):
    hasta_erisimini_dogrula(hid)
    adimlar = [('DELETE FROM Hasta WHERE HastaID = ?', (hid,))]
    if not getattr(DB, 'doktor_rls', False):
        adimlar = [('DELETE FROM HastaEsik WHERE HastaID = ?', (hid,)),
                   ('DELETE FROM HastaDoktor WHERE HastaID = ?', (hid,))] + adimlar
    ok = calistir(adimlar, f'{hid} numaralı hasta ve doktor atamaları silindi.', silme=True)
    return redirect(url_for('hastalar') if ok else url_for('hasta', hid=hid))


def cizgi_grafik(seri, tur, anomali_olcum, esik, kisisel=(False, False), hid=None, W=860, H=260):
    if not seri: return None
    pl, pr, pt, pb = 46, 14, 14, 30
    xs = [dt(r['OlcumZamani']) for r in seri]; ys = [float(r['Deger']) for r in seri]
    alt, ust = esik
    lo = min(ys + [v for v in (alt, ust) if v is not None]); hi = max(ys + [v for v in (alt, ust) if v is not None])
    pad = (hi - lo) * 0.12 or 1; lo -= pad; hi += pad
    t0, t1 = min(xs), max(xs); span = (t1 - t0).total_seconds() or 1
    X = lambda t: pl + (t - t0).total_seconds() / span * (W - pl - pr)
    Y = lambda v: pt + (hi - v) / (hi - lo) * (H - pt - pb)
    noktalar = [(round(X(x), 1), round(Y(y), 1), y, r['OlcumID'], x, esik_disi(tur, y, hid), r['OlcumID'] in anomali_olcum) for x, y, r in zip(xs, ys, seri)]
    yol = ' '.join(f'{"M" if i == 0 else "L"}{n[0]},{n[1]}' for i, n in enumerate(noktalar))
    eksen = []
    for i in range(5):
        v = lo + (hi - lo) * i / 4; eksen.append((round(Y(v), 1), f_sayi(v, 1 if tur == 3 else 0)))
    gunler = []
    g = datetime(t0.year, t0.month, t0.day) + timedelta(days=1)
    while g < t1:
        gunler.append((round(X(g), 1), g.strftime('%d.%m'))); g += timedelta(days=2)
    esik_cizgi = [(round(Y(v), 1), v, ks) for v, ks in zip((alt, ust), kisisel) if v is not None]
    return {'W': W, 'H': H, 'yol': yol, 'noktalar': noktalar, 'eksen': eksen, 'gunler': gunler, 'esikler': esik_cizgi, 'kisisel': kisisel,
            'pl': pl, 'pr': pr, 'pt': pt, 'pb': pb, 'renk': TUR_RENK.get(tur, '#8b6cc1')}


@app.route('/olcumler')
def olcumler():
    a = request.args
    kosul, p = [hasta_kapsami('o.HastaID')], []
    hasta_f, tur_f = tamsayi(a.get('hasta')), tamsayi(a.get('tur'))
    bas_f, bit_f = tarih_coz(a.get('bas', ''), ('%Y-%m-%d',)), tarih_coz(a.get('bit', ''), ('%Y-%m-%d',))
    if hasta_f is not None: kosul.append('o.HastaID = ?'); p.append(hasta_f)
    if tur_f is not None: kosul.append('o.OlcumTuruID = ?'); p.append(tur_f)
    if bas_f: kosul.append('o.OlcumZamani >= ?'); p.append(bas_f)
    if bit_f: kosul.append('o.OlcumZamani < ?'); p.append(bit_f + timedelta(days=1))
    w = (' WHERE ' + ' AND '.join(kosul)) if kosul else ''
    toplam = DB.val('SELECT COUNT(*) AS n FROM SaglikOlcumu o' + w, *p)
    boyut = 40
    s = min(max(1, tamsayi(a.get('s', 1), 1)), max(1, -(-toplam // boyut)))
    rows = DB.q("""SELECT o.OlcumID, o.OlcumZamani, o.Deger, t.OlcumTuruID, t.TurAdi, t.Birim, h.HastaID, h.Ad, h.Soyad,
        (SELECT COUNT(*) FROM Anomali x WHERE x.OlcumID = o.OlcumID) AS AnomaliSayisi
        FROM SaglikOlcumu o JOIN OlcumTuru t ON t.OlcumTuruID = o.OlcumTuruID JOIN Hasta h ON h.HastaID = o.HastaID"""
                + w + ' ORDER BY o.OlcumZamani DESC, o.OlcumID DESC' + DB.sayfa(boyut, (s - 1) * boyut), *p)
    hastalar_ = DB.q('SELECT HastaID, Ad, Soyad FROM Hasta WHERE ' + hasta_kapsami() + ' ORDER BY Ad, Soyad')
    turler = DB.q('SELECT * FROM OlcumTuru ORDER BY OlcumTuruID')
    return render_template('olcumler.html', rows=rows, toplam=toplam, s=s, sayfa_sayisi=max(1, -(-toplam // boyut)),
                           hastalar=hastalar_, turler=turler, a=a, simdi=datetime.now().strftime('%Y-%m-%dT%H:%M'))


UYARI_URET_SQL = """INSERT INTO AcilUyari (UyariID, OlcumID, OlusturmaZamani)
SELECT ?, o.OlcumID, o.OlcumZamani
FROM SaglikOlcumu AS o
JOIN OlcumTuru AS t ON t.OlcumTuruID = o.OlcumTuruID
LEFT JOIN HastaEsik AS e ON e.HastaID = o.HastaID AND e.OlcumTuruID = o.OlcumTuruID
WHERE o.OlcumID = ?
  AND (o.Deger < COALESCE(e.AltEsik, t.AltEsik) OR o.Deger > COALESCE(e.UstEsik, t.UstEsik))"""


@app.route('/olcum-ekle', methods=['POST'])
def olcum_ekle():
    f = request.form
    geri = guvenli_geri(f.get('geri'), url_for('olcumler'))
    hid, tur = tamsayi(f.get('hasta')), tamsayi(f.get('tur'))
    if hid is None or tur is None:
        reddet('Hasta ve ölçüm türü seçilmelidir.')
        return redirect(geri)
    hasta_erisimini_dogrula(hid)
    simdi = datetime.now().replace(microsecond=0)
    zaman = tarih_coz(f['zaman'], ('%Y-%m-%dT%H:%M', '%Y-%m-%dT%H:%M:%S')) if f.get('zaman') else simdi
    try:
        if zaman is None:
            raise GirisHatasi('Ölçüm zamanı geçerli bir tarih ve saat olmalıdır.')
        if zaman > simdi + timedelta(minutes=5):
            raise GirisHatasi('Ölçüm zamanı gelecekte olamaz.')
        deger = ondalik(f.get('deger'), 'Değer')
        if deger is None:
            raise GirisHatasi('Ölçüm değeri girilmelidir.')
        if tur in FIZIKSEL_SINIR and deger > FIZIKSEL_SINIR[tur]:
            raise GirisHatasi(f'Bu ölçüm türü için {f_sayi(FIZIKSEL_SINIR[tur])} üzerindeki değer fiziksel olarak mümkün değildir.')
    except GirisHatasi as e:
        reddet(str(e))
        return redirect(geri)
    oid = DB.sonraki('SaglikOlcumu', 'OlcumID'); uid = DB.sonraki('AcilUyari', 'UyariID')
    adimlar = [('INSERT INTO SaglikOlcumu (OlcumID, HastaID, OlcumTuruID, OlcumZamani, Deger) VALUES (?, ?, ?, ?, ?)',
                (oid, hid, tur, zaman, deger)),
               (UYARI_URET_SQL, (uid, oid))]
    if calistir(adimlar, f'{oid} numaralı ölçüm eklendi.'):
        if DB.val('SELECT COUNT(*) AS n FROM AcilUyari WHERE UyariID = ?', uid):
            alt, ust = etkin_esik(tur, hid)
            hangi = 'kişisel' if (hid, tur) in esikler()[1] else 'genel'
            session['son']['mesaj'] += (f' Değer {hangi} eşiğin dışında olduğu için ({f_sayi(alt) if alt is not None else "—"} – '
                                        f'{f_sayi(ust) if ust is not None else "—"}) {uid} numaralı uyarı da oluşturuldu; Durum verilmediği için DEFAULT: Açık.')
        else:
            session['son']['mesaj'] += ' Değer eşiklerin içinde olduğu için ikinci INSERT ... SELECT satır eklemedi; uyarı oluşmadı.'
        session.modified = True
    return redirect(geri)


@app.route('/uyarilar')
def uyarilar():
    d = request.args.get('durum', 'Açık'); k = request.args.get('kaynak', ''); benim = request.args.get('benim', '')
    kosul, p = [hasta_kapsami('h.HastaID')], []
    if d: kosul.append('u.Durum = ?'); p.append(d)
    if k == 'esik': kosul.append('u.OlcumID IS NOT NULL')
    if k == 'model': kosul.append('u.AnomaliID IS NOT NULL')
    w = (' WHERE ' + ' AND '.join(kosul)) if kosul else ''
    rows = DB.q(UYARI_SQL + w + ' ORDER BY u.OlusturmaZamani DESC, u.UyariID DESC', *p)
    sayac = {r['Durum']: r['n'] for r in DB.q(
        'SELECT v.Durum, COUNT(*) AS n FROM vw_UyariDetay v WHERE ' + hasta_kapsami('v.HastaID') +
        ' GROUP BY v.Durum')}
    return render_template('uyarilar.html', rows=rows, d=d, k=k, sayac=sayac, benim=benim)


@app.route('/uyari/<int:uid>/durum', methods=['POST'])
def uyari_durum(uid):
    yeni = request.form.get('durum', '')
    geri = guvenli_geri(request.form.get('geri'), url_for('uyarilar'))
    r = DB.one(UYARI_SQL + ' WHERE u.UyariID = ?', uid)
    if not r:
        abort(404)
    hasta_erisimini_dogrula(r['HastaID'])
    if yeni not in DURUMLAR:
        reddet('Uyarı durumu yalnızca Açık, İncelendi veya Kapandı olabilir.')
        return redirect(geri)
    if yeni == r['Durum']:
        reddet(f'{uid} numaralı uyarının durumu zaten "{yeni}"; değişiklik yapılmadı.')
        return redirect(geri)
    did = aktif_doktor()
    lid = DB.sonraki('DenetimLogu', 'LogID')
    calistir([('UPDATE AcilUyari SET Durum = ? WHERE UyariID = ?', (yeni, uid)),
              ('INSERT INTO DenetimLogu (LogID, HastaID, DoktorID, Islem) VALUES (?, ?, ?, ?)',
               (lid, r['HastaID'], did, f'{uid} numaralı uyarı: {yeni}'))],
             f'{uid} numaralı uyarının durumu "{yeni}" yapıldı ve işlem denetim kaydına yazıldı.')
    return redirect(geri)


@app.route('/doktorlar')
def doktorlar():
    rows = DB.q("""SELECT d.DoktorID, d.Ad, d.Soyad, u.UzmanlikAdi,
        CASE WHEN d.DoktorID = ? THEN (SELECT COUNT(*) FROM HastaDoktor x WHERE x.DoktorID = d.DoktorID) ELSE 0 END AS HastaSayisi,
        CASE WHEN d.DoktorID = ? THEN (SELECT COUNT(*) FROM DenetimLogu l WHERE l.DoktorID = d.DoktorID) ELSE 0 END AS IslemSayisi
        FROM Doktor d JOIN Uzmanlik u ON u.UzmanlikID = d.UzmanlikID ORDER BY u.UzmanlikAdi, d.Ad""",
        aktif_doktor(), aktif_doktor())
    uz = DB.q("""SELECT u.UzmanlikID, u.UzmanlikAdi, COUNT(d.DoktorID) AS n FROM Uzmanlik u
        LEFT JOIN Doktor d ON d.UzmanlikID = u.UzmanlikID GROUP BY u.UzmanlikID, u.UzmanlikAdi ORDER BY u.UzmanlikID""")
    return render_template('doktorlar.html', rows=rows, uz=uz)


@app.route('/doktor/<int:did>')
def doktor(did):
    if did != aktif_doktor():
        abort(404)
    d = DB.one('SELECT d.DoktorID, d.Ad, d.Soyad, d.UzmanlikID, u.UzmanlikAdi FROM Doktor d JOIN Uzmanlik u ON u.UzmanlikID = d.UzmanlikID WHERE d.DoktorID = ?', did)
    hs = DB.q("""SELECT h.HastaID, h.Ad, h.Soyad, h.DogumTarihi, x.AtamaTarihi FROM HastaDoktor x JOIN Hasta h ON h.HastaID = x.HastaID
        WHERE x.DoktorID = ? ORDER BY h.Ad""", did)
    uy = DB.q(UYARI_SQL + ' WHERE u.Durum = ? AND h.HastaID IN (SELECT HastaID FROM HastaDoktor WHERE DoktorID = ?) ORDER BY u.OlusturmaZamani DESC', 'Açık', did)
    return render_template('doktor.html', d=d, hs=hs, uy=uy)


@app.route('/denetim')
def denetim():
    rows = DB.q("""SELECT l.LogID, l.Islem, l.IslemZamani, h.HastaID, h.Ad AS HAd, h.Soyad AS HSoyad, d.Ad AS DAd, d.Soyad AS DSoyad
        FROM DenetimLogu l JOIN Hasta h ON h.HastaID = l.HastaID JOIN Doktor d ON d.DoktorID = l.DoktorID
        WHERE l.DoktorID = ? AND """ + hasta_kapsami('l.HastaID') +
        " ORDER BY l.IslemZamani DESC, l.LogID DESC" + DB.sayfa(150), aktif_doktor())
    return render_template('denetim.html', rows=rows)


def senaryolar():
    did = aktif_doktor()
    scope = hasta_kapsami('h.HastaID')
    h = DB.one('SELECT h.HastaID, h.Ad, h.Soyad FROM Hasta h WHERE ' + scope + ' ORDER BY h.HastaID' + DB.sayfa(1))
    if not h:
        return []
    x = {'HastaID': h['HastaID'], 'DoktorID': did}
    o = DB.one('SELECT o.OlcumID FROM SaglikOlcumu o WHERE ' + hasta_kapsami('o.HastaID') +
               ' ORDER BY o.OlcumID' + DB.sayfa(1))
    an = DB.one('SELECT a.AnomaliID, a.OlcumID FROM Anomali a JOIN SaglikOlcumu o ON o.OlcumID = a.OlcumID WHERE ' +
                hasta_kapsami('o.HastaID') + ' ORDER BY a.AnomaliID' + DB.sayfa(1))
    iki = DB.one('SELECT a.OlcumID, COUNT(*) AS n FROM Anomali a JOIN SaglikOlcumu o ON o.OlcumID = a.OlcumID WHERE ' +
                 hasta_kapsami('o.HastaID') + ' GROUP BY a.OlcumID HAVING COUNT(*) > 1 ORDER BY a.OlcumID' + DB.sayfa(1))
    yo = DB.sonraki('SaglikOlcumu', 'OlcumID'); yu = DB.sonraki('AcilUyari', 'UyariID'); ya = DB.sonraki('Anomali', 'AnomaliID')
    yh = DB.sonraki('Hasta', 'HastaID')
    z = datetime(2026, 12, 11, 9, 0)
    ht = DB.one('SELECT x.HastaID, x.DoktorID FROM HastaDoktor x WHERE x.DoktorID = ? '
                'AND NOT EXISTS (SELECT 1 FROM HastaEsik e WHERE e.HastaID = x.HastaID AND e.OlcumTuruID = 1) '
                'ORDER BY x.HastaID' + DB.sayfa(1), did)
    atanmis = {d['DoktorID'] for d in hasta_doktorlari(ht['HastaID'])} if ht else set()
    yabanci = next((d['DoktorID'] for d in DB.q('SELECT DoktorID FROM Doktor ORDER BY DoktorID') if d['DoktorID'] not in atanmis), None)
    genel = esikler()[0]
    ke = ke2 = None
    for e in DB.q('SELECT e.HastaID, e.OlcumTuruID, e.UstEsik, t.TurAdi, t.Birim FROM HastaEsik e JOIN OlcumTuru t ON t.OlcumTuruID = e.OlcumTuruID '
                  'WHERE e.UstEsik IS NOT NULL AND ' + hasta_kapsami('e.HastaID') + ' ORDER BY e.OlcumTuruID DESC, e.HastaID'):
        g_ust = genel.get(e['OlcumTuruID'], (None, None))[1]
        if g_ust is None or float(e['UstEsik']) == g_ust:
            continue
        ke2 = DB.one('SELECT x.HastaID FROM HastaDoktor x WHERE x.DoktorID = ? AND NOT EXISTS (SELECT 1 FROM HastaEsik k '
                     'WHERE k.HastaID = x.HastaID AND k.OlcumTuruID = ?) ORDER BY x.HastaID' + DB.sayfa(1), did, e['OlcumTuruID'])
        if ke2:
            ke = dict(e, GenelUst=g_ust, Deger=round((float(e['UstEsik']) + g_ust) / 2, 1))
            break
    gerek = {'o': o is not None, 'an': an is not None, 'iki': iki is not None, 'ht': ht is not None and yabanci is not None,
             'ke': ke is not None}
    o = o or {'OlcumID': 0}; an = an or {'AnomaliID': 0, 'OlcumID': 0}; ht = ht or {'HastaID': 0, 'DoktorID': did}
    ke2 = ke2 or {'HastaID': 0}
    ke = ke or {'HastaID': 0, 'OlcumTuruID': 0, 'UstEsik': 0, 'TurAdi': '', 'Birim': '', 'GenelUst': 0, 'Deger': 0}
    if ke['UstEsik'] and float(ke['UstEsik']) > ke['GenelUst']:
        etki_neden = (f'Kişisel üst eşiği {f_sayi(ke["UstEsik"])} olan hastada {f_sayi(ke["Deger"])} {ke["Birim"]} eşiğin içinde kaldığı için uyarı oluşmaz; '
                      f'diğer hastada genel eşik ({f_sayi(ke["GenelUst"])}) geçerli olduğu için uyarı oluşur.')
    else:
        etki_neden = (f'Kişisel üst eşiği {f_sayi(ke["UstEsik"])} olan hastada {f_sayi(ke["Deger"])} {ke["Birim"]} eşiği aştığı için uyarı oluşur; '
                      f'diğer hastada genel eşik ({f_sayi(ke["GenelUst"])}) geçerli olduğu için uyarı oluşmaz.')
    yarin = date.today() + timedelta(days=1)
    ins = 'INSERT INTO SaglikOlcumu (OlcumID, HastaID, OlcumTuruID, OlcumZamani, Deger) VALUES (?, ?, ?, ?, ?)'
    S = [
     dict(kod='cift-olcum', grup='Neden?', baslik='Aynı hastaya aynı anda iki nabız ölçümü eklenebiliyor mu?',
          soru='Aynı hastaya, aynı dakikada, aynı türden iki ölçüm ekliyoruz. Veri tabanı buna izin veriyor mu?',
          adimlar=[(ins, (yo, h['HastaID'], 1, z, 92)), (ins, (yo + 1, h['HastaID'], 1, z, 95))],
          goster=('SELECT OlcumID, HastaID, OlcumTuruID, OlcumZamani, Deger FROM SaglikOlcumu WHERE HastaID = ? AND OlcumZamani = ?', (h['HastaID'], z)),
          beklenen='kabul',
          neden='Evet, izin veriyor. SaglikOlcumu tablosunun birincil anahtarı OlcumID’dir ve her ölçüm yeni bir numara aldığı için iki satır da '
                'geçerlidir. (HastaID, OlcumTuruID, OlcumZamani) üçlüsü için bir UNIQUE kısıtı tanımlanmadığından veri tabanı bu tekrarı yakalamaz. '
                'Bu bilinçli bir karar da olabilir (aynı anda iki cihazdan okuma gelmesi), unutulmuş bir kural da. İstenmiyorsa tabloya '
                '(HastaID, OlcumTuruID, OlcumZamani) için UNIQUE kısıtı eklenir.'),
     dict(kod='cift-atama', grup='Neden?', baslik='Aynı hasta aynı doktora iki kez atanabilir mi?',
          soru=f'{x["HastaID"]} numaralı hasta zaten {x["DoktorID"]} numaralı doktora atanmış. Aynı atamayı tekrar ekliyoruz.',
          adimlar=[('INSERT INTO HastaDoktor (HastaID, DoktorID) VALUES (?, ?)', (x['HastaID'], x['DoktorID']))],
          beklenen='hata', kisit='PK_HastaDoktor',
          neden='Hayır. Ölçümlerin aksine HastaDoktor tablosunda (HastaID, DoktorID) birlikte birincil anahtardır; bu yüzden aynı eşleşme ikinci kez eklenemez.'),
     dict(kod='iki-anomali', grup='Neden?', baslik='Bir ölçüm için iki anomali kaydı olabilir mi?',
          soru='Aynı ölçüme bağlı birden fazla anomali kaydı olan bir örneği listeliyoruz.',
          adimlar=[], gerek='iki',
          goster=('SELECT a.AnomaliID, a.OlcumID, a.ModelSurumu, a.GuvenSkoru FROM Anomali a WHERE a.OlcumID = ? ORDER BY a.AnomaliID', (iki['OlcumID'] if iki else 0,)),
          beklenen='kabul',
          neden='Evet. Anomali ile SaglikOlcumu arasında 1–N ilişki vardır: aynı ölçüm farklı model sürümleri tarafından ayrı ayrı işaretlenebilir. '
                'Bu yüzden Anomali tablosunda OlcumID üzerinde UNIQUE kısıtı yoktur.'),
     dict(kod='fk-sil', grup='Yabancı anahtar (FK)', baslik='Ölçümü olan bir hastayı silme',
          soru=f'{h["HastaID"]} numaralı hasta ({h["Ad"]} {h["Soyad"]}) siliniyor; hastanın ölçümleri ve atamaları var.',
          adimlar=[('DELETE FROM Hasta WHERE HastaID = ?', (h['HastaID'],))],
          beklenen='hata', kisit='FK_SaglikOlcumu_Hasta',
          neden='Silme reddedilir; aksi hâlde ölçümler sahipsiz kalırdı. Hastayı silmek için önce ona bağlı kayıtların silinmesi gerekir.'),
     dict(kod='ck-deger', grup='CHECK', baslik='Negatif ölçüm değeri girme',
          soru='Nabız değeri olarak -5 giriyoruz.',
          adimlar=[(ins, (yo, h['HastaID'], 1, z, -5))],
          beklenen='hata', kisit='CK_SaglikOlcumu_Deger', neden=KISIT_ACIKLAMA['CK_SaglikOlcumu_Deger']),
     dict(kod='ck-skor', grup='CHECK', baslik='Güven skoru 1,5 olan anomali',
          soru='Model çıktısı olarak 1,5 güven skoru yazıyoruz.',
          adimlar=[('INSERT INTO Anomali (AnomaliID, OlcumID, ModelSurumu, GuvenSkoru) VALUES (?, ?, ?, ?)', (ya, o['OlcumID'], 'demo-v2', 1.5))], gerek='o',
          beklenen='hata', kisit='CK_Anomali_GuvenSkoru', neden=KISIT_ACIKLAMA['CK_Anomali_GuvenSkoru']),
     dict(kod='ck-dogum', grup='CHECK', baslik='Gelecek tarihli doğum tarihi',
          soru=f'Doğum tarihi {yarin.strftime("%d.%m.%Y")} olan bir hasta ekliyoruz.',
          adimlar=[('INSERT INTO Hasta (HastaID, Ad, Soyad, DogumTarihi) VALUES (?, ?, ?, ?)', (yh, 'Deneme', 'Hasta', yarin))],
          beklenen='hata', kisit='CK_Hasta_DogumTarihi', neden=KISIT_ACIKLAMA['CK_Hasta_DogumTarihi']),
     dict(kod='ck-kaynak', grup='CHECK', baslik='Hem ölçüme hem anomaliye bağlı uyarı',
          soru='Bir uyarıda OlcumID ve AnomaliID alanlarının ikisini birden dolduruyoruz.',
          adimlar=[('INSERT INTO AcilUyari (UyariID, OlcumID, AnomaliID) VALUES (?, ?, ?)', (yu, an['OlcumID'], an['AnomaliID']))], gerek='an',
          beklenen='hata', kisit='CK_AcilUyari_Kaynak', neden=KISIT_ACIKLAMA['CK_AcilUyari_Kaynak']),
     dict(kod='ck-durum', grup='CHECK', baslik='Tanımsız bir uyarı durumu',
          soru='Uyarı durumuna “Bekliyor” yazıyoruz.',
          adimlar=[('INSERT INTO AcilUyari (UyariID, OlcumID, Durum) VALUES (?, ?, ?)', (yu, o['OlcumID'], 'Bekliyor'))], gerek='o',
          beklenen='hata', kisit='CK_AcilUyari_Durum', neden=KISIT_ACIKLAMA['CK_AcilUyari_Durum']),
     dict(kod='fk-esik', grup='Kişisel eşik', baslik='Hastayı takip etmeyen doktor kişisel eşik belirleyebilir mi?',
          soru=f'{ht["HastaID"]} numaralı hastayı takip etmeyen {yabanci} numaralı doktor, hastaya nabız eşiği tanımlamaya çalışıyor.',
          adimlar=[('INSERT INTO HastaEsik (HastaID, OlcumTuruID, AltEsik, UstEsik, BelirleyenDoktorID) VALUES (?, ?, ?, ?, ?)',
                    (ht['HastaID'], 1, 50, 115, yabanci))], gerek='ht',
          beklenen='hata', kisit='FK_HastaEsik_HastaDoktor',
          neden='Hayır. HastaEsik tablosundaki (HastaID, BelirleyenDoktorID) çifti, HastaDoktor tablosunun birleşik birincil anahtarına '
                'yabancı anahtarla bağlıdır. Doktor bu hastaya atanmamış olduğu için ekleme reddedilir.'),
     dict(kod='ck-esik', grup='Kişisel eşik', baslik='Alt eşiği üst eşikten büyük kişisel eşik',
          soru=f'{ht["HastaID"]} numaralı hastaya, kendi doktoru tarafından alt sınır 130, üst sınır 90 olan bir nabız eşiği giriliyor.',
          adimlar=[('INSERT INTO HastaEsik (HastaID, OlcumTuruID, AltEsik, UstEsik, BelirleyenDoktorID) VALUES (?, ?, ?, ?, ?)',
                    (ht['HastaID'], 1, 130, 90, ht['DoktorID']))], gerek='ht',
          beklenen='hata', kisit='CK_HastaEsik_Aralik', neden=KISIT_ACIKLAMA['CK_HastaEsik_Aralik']),
     dict(kod='esik-etki', grup='Kişisel eşik', baslik='Aynı değer iki hastada farklı sonuç verir mi?', gerek='ke',
          soru=f'{ke["HastaID"]} numaralı hastanın {ke["TurAdi"].lower()} için kişisel üst eşiği {f_sayi(ke["UstEsik"])} {ke["Birim"]}, genel üst eşik '
               f'{f_sayi(ke["GenelUst"])} {ke["Birim"]}. Bu hastaya ve bu türde kişisel eşiği olmayan {ke2["HastaID"]} numaralı hastaya aynı anda '
               f'{f_sayi(ke["Deger"])} {ke["Birim"]} ölçüm ekleyip uyarı kuralını çalıştırıyoruz.',
          adimlar=[(ins, (yo, ke['HastaID'], ke['OlcumTuruID'], z, ke['Deger'])), (UYARI_URET_SQL, (yu, yo)),
                   (ins, (yo + 1, ke2['HastaID'], ke['OlcumTuruID'], z, ke['Deger'])), (UYARI_URET_SQL, (yu + 1, yo + 1))],
          goster=('SELECT o.OlcumID, o.HastaID, o.Deger, u.UyariID, u.Durum FROM SaglikOlcumu o LEFT JOIN AcilUyari u ON u.OlcumID = o.OlcumID '
                  'WHERE o.OlcumID IN (?, ?) ORDER BY o.OlcumID', (yo, yo + 1)),
          beklenen='kabul',
          neden=etki_neden + ' Hastaya özel eşik varsa o, yoksa genel eşik kullanılır.'),
     dict(kod='df-durum', grup='DEFAULT', baslik='Durum ve zaman vermeden uyarı ekleme',
          soru='Uyarıyı yalnızca UyariID ve OlcumID ile ekliyoruz; Durum ve OlusturmaZamani yazılmıyor.',
          adimlar=[('INSERT INTO AcilUyari (UyariID, OlcumID) VALUES (?, ?)', (yu, o['OlcumID']))], gerek='o',
          goster=('SELECT UyariID, OlcumID, AnomaliID, Durum, OlusturmaZamani FROM AcilUyari WHERE UyariID = ?', (yu,)),
          beklenen='kabul',
          neden='Kayıt eklenir. DF_AcilUyari_Durum varsayılan olarak “Açık”, DF_AcilUyari_OlusturmaZamani ise o anki zamanı yazar.'),
    ]
    S = [s for s in S if gerek.get(s.get('gerek'), True)]
    if getattr(DB, 'doktor_rls', False):
        S = [s for s in S if s['kod'] not in {'cift-atama', 'ck-dogum'}]
    return S


@app.route('/kisitlar', methods=['GET', 'POST'])
def kisitlar():
    S = senaryolar(); sonuc = {}
    if request.method == 'POST':
        kod = request.form['kod']; s = next((x for x in S if x['kod'] == kod), None)
        if s is None:
            abort(404)
        ok, hata, kol, sat = DB.deneme(s['adimlar'], s.get('goster'))
        kisit = hata.kisit if hata else None
        sonuc = {'kod': kod, 'ok': ok, 'mesaj': hata.mesaj if hata else '', 'kisit': kisit, 'kol': kol, 'sat': sat}
    gruplar = []
    for s in S:
        if not gruplar or gruplar[-1][0] != s['grup']: gruplar.append((s['grup'], []))
        gruplar[-1][1].append(s)
    return render_template('kisitlar.html', gruplar=gruplar, sonuc=sonuc)


def analiz_sorgusu_kapsamla(sorgu):
    did = aktif_doktor()
    scope = f'HastaID IN (SELECT HastaID FROM HastaDoktor WHERE DoktorID = {did})'
    no = sorgu['no']
    sql = sorgu['sql']
    if no in ('A1', 'A2'):
        alias = 'h.HastaID'
        marker = 'WHERE '
        sql = sql.replace(marker, f'WHERE {alias} IN (SELECT HastaID FROM HastaDoktor WHERE DoktorID = {did}) AND ', 1)
    elif no == 'A3':
        sql = sql.replace('GROUP BY h.HastaID', f'WHERE {scope.replace("HastaID", "h.HastaID", 1)} GROUP BY h.HastaID', 1)
    elif no == 'A4':
        sql = sql.replace('WHERE u.Durum', f'WHERE x.DoktorID = {did} AND u.Durum', 1)
    elif no == 'A5':
        sql = sql.replace('GROUP BY z.UzmanlikID', f'WHERE x.HastaID IN (SELECT HastaID FROM HastaDoktor WHERE DoktorID = {did}) GROUP BY z.UzmanlikID', 1)
    elif no == 'A6':
        sql = sql.replace('GROUP BY a.ModelSurumu', f'WHERE o.HastaID IN (SELECT HastaID FROM HastaDoktor WHERE DoktorID = {did}) GROUP BY a.ModelSurumu', 1)
    return sql


@app.route('/analizler')
def analizler():
    sonuc = []
    for i, a in enumerate(analiz.ANALIZ):
        sql = analiz_sorgusu_kapsamla(a)
        try:
            kol, sat = DB.salt_okunur(sql); hata = None
        except Hata as e:
            kol, sat, hata = [], [], e.mesaj
        sonuc.append(dict(no=a['no'], baslik=a['baslik'], amac=a['amac'],
                          i=i, kol=kol, sat=sat, hata=hata))
    return render_template('analizler.html', sonuc=sonuc)


@app.route('/anomali-tarama', methods=['GET', 'POST'])
def anomali_tarama():
    sql = analiz.TARAMA_SQL.replace('WHERE i.Varyans > 0',
                                    f'WHERE {hasta_kapsami("o.HastaID")} AND i.Varyans > 0')
    sql = sql.replace('?', "N'" + analiz.TARAMA_MODEL + "'")
    kol, adaylar = DB.salt_okunur(sql)
    for r in adaylar:
        sd = float(r['Varyans']) ** 0.5
        r['z'] = abs(float(r['Deger']) - float(r['Ortalama'])) / sd
        r['skor'] = round(min(0.99, 0.55 + 0.1 * r['z']), 4)
        r['mevcut'] = DB.val('SELECT COUNT(*) AS n FROM vw_UyariDetay WHERE OlcumID = ?', r['OlcumID']) > 0
        r['uyari'] = r['skor'] >= 0.85 and not r['mevcut']
    if request.method == 'POST' and adaylar:
        aid = DB.sonraki('Anomali', 'AnomaliID'); uid = DB.sonraki('AcilUyari', 'UyariID')
        simdi = datetime.now().replace(microsecond=0); adim = []; nu = 0
        for r in adaylar:
            adim.append(('INSERT INTO Anomali (AnomaliID, OlcumID, ModelSurumu, GuvenSkoru, TespitZamani) VALUES (?, ?, ?, ?, ?)',
                         (aid, r['OlcumID'], analiz.TARAMA_MODEL, r['skor'], simdi)))
            if r['uyari']:
                adim.append(('INSERT INTO AcilUyari (UyariID, AnomaliID, OlusturmaZamani) VALUES (?, ?, ?)', (uid, aid, simdi)))
                uid += 1; nu += 1
            aid += 1
        calistir(adim, f'{len(adaylar)} ölçüm anomali olarak kaydedildi ({analiz.TARAMA_MODEL}); güven skoru 0,85 ve üzeri olan '
                       f'{nu} bulgu için uyarı oluşturuldu. Hepsi tek transaction içinde yapıldı.')
        return redirect(url_for('anomali_tarama'))
    son = DB.q(UYARI_SQL + ' WHERE a.ModelSurumu = ? AND ' + hasta_kapsami('h.HastaID') +
               ' ORDER BY u.UyariID DESC', analiz.TARAMA_MODEL)
    bulgu = DB.val('SELECT COUNT(*) AS n FROM Anomali a JOIN SaglikOlcumu o ON o.OlcumID = a.OlcumID '
                   'WHERE a.ModelSurumu = ? AND ' + hasta_kapsami('o.HastaID'), analiz.TARAMA_MODEL)
    return render_template('tarama.html', adaylar=adaylar, model=analiz.TARAMA_MODEL,
                           tarama_uyari=son, bulgu=bulgu)


SEMA = [
 ('Uzmanlik', 'Uzmanlık alanları', ['PK_Uzmanlik (UzmanlikID)', 'UQ_Uzmanlik_UzmanlikAdi']),
 ('Doktor', 'Doktorlar, uzmanlıkları ve parola hash’i', ['PK_Doktor (DoktorID)', 'FK_Doktor_Uzmanlik → Uzmanlik', 'ParolaHash (NULL: hesap kurulmadı)']),
 ('Hasta', 'Hasta kimlik bilgileri', ['PK_Hasta (HastaID)', 'CK_Hasta_DogumTarihi (bugünden sonra olamaz)', 'Telefon NULL olabilir (ALTER ile eklendi)']),
 ('HastaDoktor', 'Hasta–doktor atamaları (N–N)', ['PK_HastaDoktor (HastaID, DoktorID)', 'FK_HastaDoktor_Hasta', 'FK_HastaDoktor_Doktor', 'DF_HastaDoktor_AtamaTarihi (bugün)']),
 ('OlcumTuru', 'Ölçüm türü, birimi ve genel eşikleri', ['PK_OlcumTuru (OlcumTuruID)', 'UQ_OlcumTuru_TurAdi', 'AltEsik, UstEsik (ALTER ile eklendi)', 'CK_OlcumTuru_Esik (alt < üst)']),
 ('HastaEsik', 'Hastaya özel (kişisel) eşikler', ['PK_HastaEsik (HastaID, OlcumTuruID)', 'FK_HastaEsik_Hasta', 'FK_HastaEsik_OlcumTuru', 'FK_HastaEsik_HastaDoktor (yalnızca takip eden doktor)', 'CK_HastaEsik_EnAzBiri', 'CK_HastaEsik_Aralik (alt < üst)', 'DF_HastaEsik_GuncellemeZamani']),
 ('SaglikOlcumu', 'Zaman serisi ölçümleri', ['PK_SaglikOlcumu (OlcumID)', 'FK_SaglikOlcumu_Hasta', 'FK_SaglikOlcumu_OlcumTuru', 'CK_SaglikOlcumu_Deger (Deger > 0)', 'DF_SaglikOlcumu_OlcumZamani', 'IX_SaglikOlcumu_Hasta_Tur_Zaman (indeks)', 'TR_SaglikOlcumu_Degistirilemez (UPDATE ve DELETE engellenir)']),
 ('Anomali', 'Model bulguları', ['PK_Anomali (AnomaliID)', 'FK_Anomali_SaglikOlcumu', 'CK_Anomali_GuvenSkoru (0–1)', 'DF_Anomali_TespitZamani']),
 ('AcilUyari', 'Uyarılar (ölçümden ya da anomaliden)', ['PK_AcilUyari (UyariID)', 'FK_AcilUyari_SaglikOlcumu', 'FK_AcilUyari_Anomali', 'CK_AcilUyari_Kaynak (tam biri dolu)', 'CK_AcilUyari_Durum', 'DF_AcilUyari_Durum (Açık)', 'DF_AcilUyari_OlusturmaZamani']),
 ('DenetimLogu', 'Doktor işlemlerinin kaydı', ['PK_DenetimLogu (LogID)', 'FK_DenetimLogu_Hasta', 'FK_DenetimLogu_Doktor', 'DF_DenetimLogu_IslemZamani']),
]


@app.route('/sema')
def sema():
    sayilar = tablo_sayilari()
    return render_template('sema.html', sema=SEMA, sayilar=sayilar)


@app.route('/sema/yenile', methods=['POST'])
def sema_yenile():
    abort(403, description='Örnek verileri yeniden yükleme işlemi doktor hesaplarında kapalıdır.')


def sql_dosyasi_yaz():
    V = veri.uret(); ad = 'SaglikPlatformu'
    klasor = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sql'); os.makedirs(klasor, exist_ok=True)
    bas = (f"IF DB_ID(N'{ad}') IS NULL CREATE DATABASE {ad};\nGO\nUSE {ad};\nGO\n"
           "IF OBJECT_ID(N'guvenlik.DoktorHastaPolitikasi', N'SP') IS NOT NULL OR OBJECT_ID(N'guvenlik.DoktorSqlKimligi', N'U') IS NOT NULL\n"
           "BEGIN\n    RAISERROR(N'Satır düzeyi güvenlik kurulu; tablolar yeniden kurulmadı.', 16, 1);\n    SET NOEXEC ON;\nEND;\nGO")
    ddl = [bas, "IF OBJECT_ID(N'dbo.vw_UyariDetay', N'V') IS NOT NULL DROP VIEW dbo.vw_UyariDetay;"]
    for t in reversed(veri.SIRA): ddl.append(f"IF OBJECT_ID(N'dbo.{t}', N'U') IS NOT NULL DROP TABLE dbo.{t};")
    ddl.append('GO')
    for d in veri.DDL_MSSQL: ddl.append(d + ';\nGO')
    ddl.append('SET NOEXEC OFF;\nGO')
    dml = [f'USE {ad};\nGO'] + veri.insert_ifadeleri(V) + ['GO']
    an = [f'USE {ad};\nGO']
    for a_ in analiz.ANALIZ: an.append(f"{a_['sql']}\n")
    an.append(f"{analiz.TARAMA_SQL.replace('?', chr(78) + chr(39) + analiz.TARAMA_MODEL + chr(39))};\n")
    dosyalar = {'01_tablolar.sql': ddl, '02_ornek_veriler.sql': dml, '03_analiz_sorgulari.sql': an}
    for ad_, satir in dosyalar.items():
        with open(os.path.join(klasor, ad_), 'w', encoding='utf-8-sig') as f: f.write('\n'.join(satir) + '\n')
        print('Yazıldı:', os.path.join('sql', ad_))


def bos_port(ilk):
    import socket
    for p in range(ilk, ilk + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', p)); return p
            except OSError:
                continue
    return ilk


def parola_ayarla(doktor_id):
    if not DB.one('SELECT DoktorID FROM Doktor WHERE DoktorID = ?', doktor_id):
        raise ValueError(f'{doktor_id} numaralı doktor bulunamadı.')
    parola = getpass.getpass('Yeni parola (en az 12 karakter): ')
    tekrar = getpass.getpass('Parolayı tekrar yazın: ')
    if len(parola) < 12:
        raise ValueError('Parola en az 12 karakter olmalıdır.')
    if parola != tekrar:
        raise ValueError('Parolalar eşleşmiyor.')
    DB.islem([('UPDATE Doktor SET ParolaHash = ? WHERE DoktorID = ?',
               (generate_password_hash(parola), doktor_id))])
    print(f'{doktor_id} numaralı doktor için parola hash olarak kaydedildi.')


if __name__ == '__main__':
    if '--sql' in sys.argv:
        sql_dosyasi_yaz(); sys.exit()
    try:
        DB = Veritabani()
    except Hata as e:
        print('Veri tabanı açılamadı:', e.mesaj, file=sys.stderr)
        sys.exit(1)
    print(f'Veri tabanı: SQL Server / {DB.ad}', flush=True)
    if '--parola-ayarla' in sys.argv:
        try:
            i = sys.argv.index('--parola-ayarla')
            parola_ayarla(int(sys.argv[i + 1]))
        except (Hata, IndexError, ValueError, RuntimeError) as e:
            print('Parola ayarlanamadı:', e)
            print('Kullanım: python app.py --parola-ayarla DOKTOR_NO')
            sys.exit(1)
        sys.exit()
    if '--kur' in sys.argv:
        try:
            DB.kur()
        except Hata as e:
            print('Kurulum yapılamadı:', e.mesaj, file=sys.stderr)
            sys.exit(1)
        print('Kurulum tamamlandı:', DB.ad); sys.exit()
    import logging; logging.getLogger('werkzeug').setLevel(logging.ERROR)
    from db import ayar
    PORT = bos_port(int(ayar('port', '5050', bolum='arayuz') or 5050))
    app.config['SESSION_COOKIE_NAME'] = f'saglik_platformu_{PORT}'
    adres = f'http://127.0.0.1:{PORT}'
    print(f'Arayüz: {adres}  (kapatmak için bu pencerede Ctrl+C)')
    if '--tarayicisiz' not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(adres)).start()
    app.run(host='127.0.0.1', port=PORT, debug=False)
