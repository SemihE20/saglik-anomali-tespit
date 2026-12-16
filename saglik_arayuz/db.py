import configparser, os, re, sys
import veri
from flask import g, has_request_context

UZERINE_YAZ = '--uzerine-yaz' in sys.argv
KLASOR = os.path.dirname(os.path.abspath(__file__))
AYAR = configparser.ConfigParser(interpolation=None)
_INI = os.path.join(KLASOR, 'ayarlar.ini')
AYAR.read(_INI if os.path.exists(_INI) else os.path.join(KLASOR, 'ayarlar.ornek.ini'), encoding='utf-8')
KUR_KOMUTU = '--kur' in sys.argv


def ayar(anahtar, varsayilan='', bolum='veritabani'):
    return AYAR.get(bolum, anahtar, fallback=varsayilan).strip()


class Hata(Exception):
    def __init__(self, mesaj, kisit=None):
        super().__init__(mesaj); self.mesaj = mesaj; self.kisit = kisit


KISIT_RE = re.compile(r"\b((?:PK|FK|UQ|CK|DF)_[A-Za-z_]+)\b")


def hata_coz(e):
    if hasattr(e, 'args') and len(e.args) >= 2 and isinstance(e.args[1], (bytes, bytearray)):
        msg = e.args[1].decode('utf-8', 'replace')
        msg = msg.split('DB-Lib error message')[0].strip()
    else:
        msg = str(e.args[0] if getattr(e, 'args', None) else e)
    m = KISIT_RE.search(msg)
    return Hata(msg, m.group(1) if m else None)


def baglanti_mesaji(e):
    t = str(e)
    if isinstance(e, Hata):
        return e.mesaj
    if 'No module named' in t:
        return 'pymssql paketi kurulu değil.'
    if '18456' in t or 'Login failed' in t:
        return ('SQL Server oturum açmayı reddetti. ayarlar.ini içindeki kullanıcı ve parolayı kontrol edin; '
                'SQL Server Authentication (Mixed Mode) açık ve bu SQL oturumu etkin olmalıdır. '
                'Uygulama Windows hesabıyla giriş yapmaz.')
    if '20009' in t or 'unavailable' in t or '20002' in t:
        return (f"SQL Server'a ulaşılamadı ({ayar('sunucu')}:{ayar('port')}). "
                'SQL Server hizmetini, TCP/IP ayarını, portu ve güvenlik duvarını kontrol edin.')
    return f'SQL Server bağlantısı kurulamadı ({t[:120]}).'


class Veritabani:
    def __init__(self):
        self.ad = ayar('veritabani', 'SaglikPlatformu')
        self.doktor_rls = ayar('doktor_rls', 'false').lower() == 'true'
        try:
            if not KUR_KOMUTU and not self.val("SELECT CASE WHEN OBJECT_ID(N'dbo.HastaEsik', N'U') IS NOT NULL "
                                               "AND OBJECT_ID(N'dbo.DenetimLogu', N'U') IS NOT NULL "
                                               "AND OBJECT_ID(N'dbo.vw_UyariDetay', N'V') IS NOT NULL "
                                               "AND OBJECT_ID(N'dbo.GirisHakkiAyir', N'P') IS NOT NULL "
                                               "AND OBJECT_ID(N'dbo.DoktorParolasiDegistir', N'P') IS NOT NULL "
                                               "AND COL_LENGTH(N'dbo.OlcumTuru', N'AltEsik') IS NOT NULL "
                                               "AND COL_LENGTH(N'dbo.Doktor', N'ParolaHash') IS NOT NULL THEN 1 ELSE 0 END"):
                raise Hata('SQL Server şeması eksik. Kurulum veya şema yükseltmesini yönetici hesabıyla tamamlayın.')
            if not KUR_KOMUTU:
                yordam = self.val("SELECT OBJECT_ID(N'guvenlik.PolitikaDurumu', N'P')")
                etkin = bool(self.val('EXEC guvenlik.PolitikaDurumu')) if yordam else False
                if self.doktor_rls != etkin:
                    raise Hata('SQL Server satır güvenliği ve doktor_rls ayarı uyuşmuyor.')
        except Exception as e:
            raise Hata(baglanti_mesaji(e)) from e

    def doktor_bagla(self, doktor_id):
        if not getattr(self, 'doktor_rls', False):
            return
        bolum = f'doktor_sql_{doktor_id}'
        kullanici = ayar('kullanici', bolum=bolum)
        sifre = ayar('sifre', bolum=bolum)
        if not kullanici or not sifre:
            raise Hata('Doktorun SQL Server hesabı ayarlanmamış.')
        g.doktor_sql = (doktor_id, kullanici, sifre)

    def _baglan(self, master=False, ortak=False):
        import pymssql
        doktor = g.get('doktor_sql') if has_request_context() and not (master or ortak) else None
        kullanici = os.environ.get('VTYS_DB_USER') or ayar('kullanici', 'saglik_app')
        sifre = os.environ.get('VTYS_DB_PASSWORD') or ayar('sifre', '')
        if doktor:
            _, kullanici, sifre = doktor
        c = pymssql.connect(server=ayar('sunucu', 'localhost'), port=int(ayar('port', '1433') or 1433),
                            user=kullanici, password=sifre,
                            database='master' if master else self.ad, charset='UTF-8', login_timeout=5,
                            tds_version='7.4')
        if doktor and not g.get('doktor_sql_dogrulandi'):
            try:
                cur = c.cursor()
                cur.execute('EXEC guvenlik.KendiDoktorKimligi')
                if cur.fetchone() != (doktor[0],):
                    raise Hata('SQL Server hesabının doktor eşleştirmesi geçersiz.')
                g.doktor_sql_dogrulandi = True
            except Exception:
                c.close()
                raise
        return c

    @staticmethod
    def _sql(sql):
        return sql.replace('?', '%s')

    @staticmethod
    def _satirlar(cur):
        if cur.description is None: return [], []
        kol = [d[0] for d in cur.description]
        return kol, [dict(zip(kol, r)) for r in cur.fetchall()]

    def q(self, sql, *p, kaydet=False, ortak=False):
        c = self._baglan(ortak=ortak)
        try:
            cur = c.cursor(); cur.execute(self._sql(sql), tuple(p))
            satirlar = self._satirlar(cur)[1]
            if kaydet:
                c.commit()
            return satirlar
        except Exception as e:
            if kaydet:
                raise hata_coz(e) from e
            raise
        finally:
            c.close()

    def one(self, sql, *p):
        r = self.q(sql, *p); return r[0] if r else None

    def val(self, sql, *p, ortak=False):
        r = self.q(sql, *p, ortak=ortak); return list(r[0].values())[0] if r else None

    def islem(self, adimlar):
        c = self._baglan()
        try:
            cur = c.cursor()
            for sql, p in adimlar: cur.execute(self._sql(sql), tuple(p))
            c.commit()
        except Exception as e:
            try: c.rollback()
            except Exception: pass
            raise hata_coz(e)
        finally:
            c.close()

    def deneme(self, adimlar, goster=None):
        c = self._baglan()
        kol, sat = [], []
        try:
            cur = c.cursor()
            for sql, p in adimlar: cur.execute(self._sql(sql), tuple(p))
            if goster:
                cur.execute(self._sql(goster[0]), tuple(goster[1])); kol, sat = self._satirlar(cur)
            return True, None, kol, sat
        except Exception as e:
            return False, hata_coz(e), kol, sat
        finally:
            try: c.rollback()
            except Exception: pass
            c.close()

    def salt_okunur(self, sql):
        c = self._baglan()
        try:
            cur = c.cursor(); cur.execute(sql)
            return self._satirlar(cur)
        except Exception as e:
            raise hata_coz(e)
        finally:
            try: c.rollback()
            except Exception: pass
            c.close()

    def sonraki(self, tablo, kolon):
        if getattr(self, 'doktor_rls', False) and tablo in {'SaglikOlcumu', 'AcilUyari', 'Anomali', 'DenetimLogu', 'Hasta'}:
            return self.val(f'SELECT NEXT VALUE FOR guvenlik.{tablo}Numara')
        return (self.val(f'SELECT MAX({kolon}) AS m FROM {tablo}') or 0) + 1

    @staticmethod
    def sayfa(limit, offset=0):
        return f' OFFSET {int(offset)} ROWS FETCH NEXT {int(limit)} ROWS ONLY'

    def kur(self, veri_yukle=True):
        V = veri.uret()
        if self.ad.lower() == 'saglikplatformu' and not UZERINE_YAZ:
            raise Hata('SaglikPlatformu içindeki tablolar silinip yeniden kurulacağı için bu işlem yalnızca '
                       '"baslat_windows.bat --kur --uzerine-yaz" komutuyla yapılır.')
        m = self._baglan(master=True); m.autocommit(True)
        m.cursor().execute(f"IF DB_ID(N'{self.ad}') IS NULL CREATE DATABASE [{self.ad}]"); m.close()
        c = self._baglan(); cur = c.cursor()
        cur.execute("SELECT CASE WHEN OBJECT_ID(N'guvenlik.DoktorHastaPolitikasi', N'SP') IS NULL "
                    "AND OBJECT_ID(N'guvenlik.DoktorSqlKimligi', N'U') IS NULL THEN 0 ELSE 1 END")
        if cur.fetchone()[0]:
            c.close()
            raise Hata('Satır düzeyi güvenlik kurulu olduğu için tablolar yeniden kurulamaz. Önce yedek alın, ardından '
                       'guvenlik.DoktorHastaPolitikasi politikasını ve guvenlik şemasındaki nesneleri yönetici hesabıyla kaldırın.')
        cur.execute("IF OBJECT_ID(N'dbo.vw_UyariDetay', N'V') IS NOT NULL DROP VIEW dbo.vw_UyariDetay")
        for t in reversed(veri.SIRA): cur.execute(f"IF OBJECT_ID(N'dbo.{t}', N'U') IS NOT NULL DROP TABLE dbo.{t}")
        for d in veri.DDL_MSSQL: cur.execute(d)
        c.commit()
        if veri_yukle:
            for s in veri.insert_ifadeleri(V): cur.execute(s)
            c.commit()
        c.close()
