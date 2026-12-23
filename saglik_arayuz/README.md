# Kişiselleştirilmiş Sağlık ve Anomali Tespit Platformu

BLM3001 Veri Tabanı Yönetim Sistemleri dersi (Marmara Üniversitesi, 2026–2027 Güz) grup projesi.

Platform, hastaların nabız, kan şekeri, vücut ısısı ve oksijen satürasyonu ölçümlerini zamanıyla birlikte saklar. Bir ölçüm eşiğin dışındaysa ya da hastanın kendi ortalamasından belirgin biçimde sapıyorsa acil uyarı üretir. Doktor, uyarıdan ilgili ölçüme ve hastanın geçmişine ulaşır; yaptığı işlemler denetim kaydına yazılır. Eşikler hastaya göre kişiselleştirilebilir: bir hastanın doktoru, o hasta için genel eşikten farklı bir alt veya üst sınır belirleyebilir.

Veri tabanı Microsoft SQL Server üzerindedir. Uygulama verilere yalnızca SQL sorgularıyla erişir (pymssql, ORM yok).

**Grup üyeleri:** Süleyman Semih Erken (170424018), Esma Sude Karadağ (170424841), Berke Emin Girit (170424022)

![Genel bakış](docs/genel_bakis.png)

## Özellikler

- **Hasta takibi:** ölçüm grafiği (genel ve kişisel eşik çizgileri, eşik dışı ve anomali noktaları), tür bazında özet, doktor atama, telefon güncelleme.
- **Kişisel eşikler:** hastayı takip eden doktor, hasta ve ölçüm türü için alt/üst sınır belirler (`HastaEsik`). Yeni ölçümde uyarı kuralı önce kişisel, yoksa genel eşiği kullanır.
- **Otomatik uyarı:** ölçüm eklendiğinde `INSERT ... SELECT` ile eşik kontrolü veri tabanında yapılır; uyarı aynı transaction içinde oluşur.
- **Anomali taraması:** hasta ve tür bazında ortalama ve varyans SQL ile hesaplanır; 3 standart sapmadan fazla uzaklaşan ölçümler `Anomali` tablosuna, yüksek skorlular `AcilUyari` tablosuna yazılır.
- **Doktor hesabı:** parola hash'iyle gerçek giriş; her doktor yalnızca kendisine atanmış hasta ve uyarılara erişir, işlemler denetim kaydına yazılır.
- **Analiz raporları:** Altı farklı veri analizi sonucu.
- **Kısıt denemeleri:** PK, FK, UNIQUE, CHECK ve DEFAULT kısıtları canlı denenir; her deneme sonunda ROLLBACK yapılır.
- **Şema** sayfası ve yalnızca giriş yapan doktorun atanmış hastalarına ait analiz sonuçları. Arayüzde serbest sorgu konsolu veya çalıştırılan komut metni gösterilmez.

Ekleme, güncelleme ve silme işlemlerinden sonra kullanıcıya işlem sonucu ve anlaşılır kısıt açıklaması gösterilir.

## Veri tabanı

| Tablo | Açıklama |
|---|---|
| Uzmanlik | Doktorların uzmanlık alanları |
| Doktor | Doktorlar (Uzmanlik'e bağlı) |
| Hasta | Hasta kimlik bilgileri |
| HastaDoktor | Hasta–doktor atamaları (N–N), PK (HastaID, DoktorID) |
| OlcumTuru | Ölçüm türü, birimi ve genel eşikleri |
| HastaEsik | Hastaya özel eşikler, PK (HastaID, OlcumTuruID); eşiği belirleyen doktor HastaDoktor'a bağlı |
| SaglikOlcumu | Zaman serisi ölçümleri |
| Anomali | Model bulguları ve güven skoru |
| AcilUyari | Uyarılar; ya ölçüme ya anomaliye bağlı (CHECK) |
| DenetimLogu | Doktor işlemlerinin kaydı |

Ayrıca `vw_UyariDetay` görünümü, `IX_SaglikOlcumu_Hasta_Tur_Zaman` indeksi ve ölçüm kayıtlarının değiştirilmesini ve silinmesini engelleyen `TR_SaglikOlcumu_Degistirilemez` trigger'ı vardır. SQL dosyaları `sql/` klasöründedir:

- `01_tablolar.sql`: CREATE / ALTER / INDEX / VIEW / TRIGGER
- `02_ornek_veriler.sql`: örnek veriler (60 hasta, 14 doktor, 5.000'den fazla ölçüm)
- `03_analiz_sorgulari.sql`: rapordaki analiz sorguları
- `08_trigger_denemesi.sql`: ölçüm kaydını değiştirme ve silme denemesi (trigger ile reddedilir)

## Kurulum

Gerekenler: Python 3.9 veya üstü ve SQL Server. Windows'ta SQL Server Express, TCP/IP ve SQL Server Authentication (Mixed Mode) etkin olmalıdır. Ayrıntılı Windows/SSMS yönergeleri [kullanım kılavuzunda](../KULLANIM_KILAVUZU.md) bulunur. Windows başlatıcısı SQL Server gerektirir. Bağlantı kurulamazsa hata mesajı verip kapanır.

1. `ayarlar.ornek.ini` dosyasını `ayarlar.ini` adıyla kopyalayın; SQL Server kullanıcı adını ve şifresini yazın.
2. Windows'ta `baslat_windows.bat` dosyasını çalıştırın. Başlangıç penceresinde `Veri tabanı: SQL Server / SaglikPlatformu` satırını doğrulayın.
3. Önce aşağıdaki ayrı kurulum bölümünde belirtilen şema kontrolü izinlerini de verin. İlk doktor parolasını parola yönetimi yetkisine sahip ayrı bir SQL hesabıyla `baslat_windows.bat --parola-ayarla 13` komutunu çalıştırarak belirleyin. Hesabın `Doktor` tablosunu okuyabilmesi ve `ParolaHash` sütununu güncelleyebilmesi gerekir. Komutu başlatan oturumda `VTYS_DB_USER` ve `VTYS_DB_PASSWORD` değişkenleriyle bu hesabı seçin. Parola gizli alınır, en az 12 karakter olmalıdır ve hash olarak saklanır.
4. Başlangıç penceresinde yazan yerel adresi (genellikle `http://127.0.0.1:5050`) açın. Doktor numarası ve parola ile giriş yapılır; doktorlar yalnızca kendilerine atanmış hastalara erişebilir.

Uygulamaya girişte POST formları CSRF anahtarıyla korunur. Oturum anahtarı ilk çalıştırmada `.flask_secret_key` dosyasına üretilir; bu dosyayı silmeyin veya paylaşmayın. Süresi geçmiş bir form güvenlik nedeniyle uygulanmaz; uygulama yeniden giriş/yenileme mesajı gösterir. Arayüzde serbest SQL konsolu yoktur; örnek verileri sıfırlama özelliği de doktor hesaplarında kapalıdır.

## SQL Server kurulumu ve yetkiler

Temiz kurulumda `01_tablolar.sql` ve `02_ornek_veriler.sql` dosyalarını SSMS'de Windows yönetici hesabıyla çalıştırın. `01_tablolar.sql` mevcut proje tablolarını siler. Eski bir kurulumda yalnızca `ParolaHash` alanı eksikse yönetici `ALTER TABLE dbo.Doktor ADD ParolaHash NVARCHAR(255) NULL` ile verileri koruyarak ekleyebilir. Uygulama açılışta şemayı kontrol eder ve bağlantı kurulamazsa kapanır.

Yönetici Windows hesabıyla bir `saglik_app` SQL oturumu oluşturun. SQL Server parola ilkesini etkin tutun ve güçlü bir parola verin. Ardından proje klasöründen `sqlcmd -S tcp:127.0.0.1,1433 -E -C -b -i sql/04_uygulama_yetkileri.sql -v VTYS_DB_NAME=SaglikPlatformu` çalıştırın. Uygulama oturumuna yalnızca bu betikteki rolü verin. `ayarlar.ini` dosyasında `saglik_app` bağlantısını ayarlayın. Şema değişikliği veya referans tablolarına yazma gerektiren üç kısıt deneyi SQL Server arayüzünde gösterilmez.

Uygulama rolü kurulduktan sonra aynı SQLCMD komutunu sql/06_giris_yonetimi.sql için çalıştırın. On dakikalık pencere içinde doktor başına sekiz, istemci IP adresi başına otuz denemeye izin verilir. Başarılı girişten sonra doktorun hesap sayacı sıfırlanır; var olan kurulumda bu yordamın eklenmesi için 06 betiği bir kez daha çalıştırılır. Doktorlar giriş yaptıktan sonra **Parolayı değiştir** ekranını kullanabilir. Değişiklik diğer oturumlarda da yeniden giriş gerektirir.

Yeni kurulumda parola yönetimi için rastgele 32 bayt üretin ve onaltılık metne çevirin. Bu metnin ASCII baytlarının SHA-256 özetini SQL yöneticisiyle dbo.ParolaYazmaYetkisi tablosuna Kimlik = 1 ve AnahtarHash = 0x<özet> olarak yazın. Anahtar metnini yerel ayarlar.ini dosyasındaki parola_yazma_anahtari satırına ekleyin veya VTYS_PASSWORD_CHANGE_TOKEN ortam değişkeninden verin.

## Doktor kapsamı ve gerçek hasta verisi

Mevcut kurulumun yedeğini aldıktan sonra, SQL Server yönetim yetkisi olan Windows hesabıyla uygulama klasöründe `python rls_kur.py` çalıştırın. Betik `sql/07_doktor_satir_guvenligi.sql` politikasını etkinleştirir, mevcut her doktor için ayrı SQL hesabı oluşturur ve bağlantı bilgilerini yerel `ayarlar.ini` dosyasına yazar. Bu dosya SQL parolalarını içerir ve paketlenmez.

Ortak `saglik_app` hesabı giriş ve parola yönetimi için kullanılır. Flask oturumu doğrulandıktan sonra hasta sorguları ilgili doktorun ayrı SQL hesabıyla çalışır. SQL Server doktor eşlemesini hesabın SID değeriyle doğrular. Aynı hastaya atanmış doktorlar o hastayı görebilir. Yeni hasta kaydı ile ilk atama tek SQL işlemi içinde oluşturulur. Atama ekleme ve kaldırma yordamı çağıran doktorun hastaya zaten atanmış olmasını denetler.

İki ayrı SQL kimliğiyle çalışan Flask entegrasyon testi için `VTYS_TEST_SQL_SERVER` belirlendikten sonra `python -m unittest discover -s tests -p test_doctor_rls.py -v` çalıştırın.

## Yedekleme ve geri yükleme

Giriş denemesi sayaçları yedeklemeden bağımsız temizlenir. Windows Görev Zamanlayıcı'daki `VTYS-GirisDenemesi-Temizlik` görevi her gün 19.15'te `giris_temizle.ps1` betiğini çalıştırır. Yordam 24 saatten eski sayaçları siler. Çalışma sonucu `%LOCALAPPDATA%\VTYS\GirisBakimi\temizlik.log` dosyasına yazılır. İkinci yedek kopyası isteğe bağlıdır.

%PROGRAMDATA%\VTYS\SqlYedekleri klasörünü oluşturun. Yedekleme hesabı ve SQL Server hizmeti bu klasöre yazabilmeli. SQL Server yönetici yetkisi bulunan Windows hesabından yedekle.ps1 betiğini -GeriYuklemeyiDene ve -IkinciKopya seçenekleriyle çalıştırın. İkinci hedef bağımsız disk veya erişimi kısıtlanmış ağ paylaşımı olmalıdır. Betik yeni yedeği doğrular, kopyayı SHA-256 ile karşılaştırır ve geri yükleme denemesinde ayrı veritabanında DBCC CHECKDB çalıştırır. 30 günden eski yönetilen yedekleri temizler ve en yeni yedi yedeği korur. Yerel diskte 5 GB'ın altında alan kalması veya ikinci kopyanın tamamlanamaması günlükte uyarı ve görev sonucu 2 üretir. Günlük %LOCALAPPDATA%\VTYS\Yedekleme\yedekleme.log dosyasındadır. -SaklamaGunu ve -DiskUyariGB ile varsayılanlar değiştirilebilir.

## Üretim sunumu ve testler

İç ağda Caddyfile.ic-ag.ornek ve Caddy'nin yerel sertifika otoritesini kullanın. İç DNS kaydı sunucuyu göstermeli ve istemciler bu sertifika otoritesine güvenmelidir. saglık.sizin-vtys için VTYS_DOMAIN ve Waitress'in uretim_alani değeri xn--saglk-q4a.sizin-vtys olmalıdır.

`baslat_windows.bat` yerel gösterim içindir. Ağda sunum için Caddy ile Waitress'i aynı makinede çalıştırın. `VTYS_DOMAIN` değişkenini sertifikası alınabilen alan adına ayarlayın. Uygulama klasöründe `python uretim.py` ve `caddy run --config Caddyfile.ornek --adapter caddyfile` çalıştırın. Caddy dış trafiği HTTPS üzerinden alır, Waitress `127.0.0.1:8080` dinler ve uygulama oturum çerezi yalnızca HTTPS ile gönderilir. Ağ erişimi açılmadan demo doktor parolalarını değiştirin, yönetici SQL hesaplarının parolalarını gözden geçirin ve SQL Server portuna erişimi gerekli makinelerle sınırlandırın. Alan adı ve sertifikayı gerçek dağıtım ortamında doğrulayın. [Flask Waitress kılavuzu](https://flask.palletsprojects.com/en/stable/deploying/waitress/) · [Caddy ters vekil kılavuzu](https://caddyserver.com/docs/quick-starts/reverse-proxy)

Uygulama klasöründe `python -m unittest discover -s tests -v` çalıştırın. SQL Server entegrasyonunu da çalıştırmak için PowerShell'de `$env:VTYS_TEST_SQL_SERVER = 'tcp:127.0.0.1,1433'` ayarlayın. Windows yönetici hesabı `sqlcmd` ile sentetik verili geçici bir veritabanı oluşturur. Testler uygulama rolüyle çalışır ve bitince geçici veritabanı silinir. Entegrasyon hedefi ve `ayarlar.ini` aynı SQL Server örneğini göstermelidir.

Eşik ve anomali kuralları eğitim amaçlıdır. SQL Server testleri, kuralların kodlandığı şekilde çalıştığını doğrular. Klinik kullanım için sorumlu uzmanların amaçlanan kullanım ve performans ölçütlerini belirlemesi, kuralların bağımsız ve uygun veride değerlendirilmesi ve sonuçların onaylanması gerekir.

## Proje yapısı

```
app.py          Flask uygulaması (sayfalar, SQL sorguları)
db.py           SQL Server bağlantısı, transaction ve hata yönetimi
veri.py         Tablo tanımları (DDL) ve örnek veri üretimi
analiz.py       Analiz sorguları ve anomali taraması sorgusu
sql/            SSMS / VS Code'da çalıştırılabilir SQL dosyaları
templates/      Sayfa şablonları
static/         Stil dosyası
docs/           Ekran görüntüleri
```

![Hasta detayı](docs/hasta_detay.png)

### Ayrı bir SQL Server veritabanında kurulum

01 ve 02 betiklerinin hedefi sabit olarak SaglikPlatformu yazılmıştır. Dolu bir veritabanında 01 betiğini çalıştırmayın. Temiz kurulum provasında önce kullanılmayan bir veritabanı adı belirleyin. 01 ve 02 betiklerinin kopyalarında bütün SaglikPlatformu ifadelerini bu adla değiştirin. 04 ve 06 için SQLCMD değişkeni VTYS_DB_NAME ve ayarlar.ini içindeki veritabani değeri aynı adı taşımalıdır. Teste özel SQL oturumu kullanıyorsanız 04 içindeki FOR LOGIN eşlemesini bu oturuma yönlendirin.

Doktor parolası tanımlamak için ayrı SQL hesabını hedef veritabanında bir kullanıcıyla eşleştirin. RLS kurulumu tamamlandıktan sonra aşağıdaki örnekteki ParolaYoneticisi adını bu kullanıcıyla değiştirin. Başlangıç kontrolü nesnelerin görünür olmasını ve politika durumunun okunmasını gerektirir.

```sql
GRANT SELECT ON dbo.Doktor TO [ParolaYoneticisi];
GRANT UPDATE ON dbo.Doktor (ParolaHash) TO [ParolaYoneticisi];
GRANT VIEW DEFINITION ON dbo.HastaEsik TO [ParolaYoneticisi];
GRANT VIEW DEFINITION ON dbo.DenetimLogu TO [ParolaYoneticisi];
GRANT VIEW DEFINITION ON dbo.vw_UyariDetay TO [ParolaYoneticisi];
GRANT VIEW DEFINITION ON dbo.GirisHakkiAyir TO [ParolaYoneticisi];
GRANT VIEW DEFINITION ON dbo.DoktorParolasiDegistir TO [ParolaYoneticisi];
GRANT VIEW DEFINITION ON dbo.OlcumTuru TO [ParolaYoneticisi];
GRANT EXECUTE ON guvenlik.PolitikaDurumu TO [ParolaYoneticisi];
```

Parola ayarlama işlemi bitince yönetim hesabına ait ortam değişkenlerini kaldırın. Uygulamayı kısıtlı uygulama hesabıyla başlatın.
