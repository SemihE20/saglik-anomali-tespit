# Mac'te çalıştırma (PyCharm + VS Code + Docker SQL Server)

Bu klasör yalnızca senin bilgisayarın için. Hocaya gönderilmez.

## 1. SQL Server'ı hazırla (VS Code)

1. Docker Desktop'ta SQL Server konteynerinin çalıştığından (yeşil) emin ol.
2. VS Code'da SQL Server eklentisiyle bağlan: sunucu `localhost,1433`, kullanıcı `sa`, kendi sa parolan.
3. Aşağıdaki üç dosyayı bu sırayla aç ve her birini çalıştır (Run Query / ⌘⇧E):
   1. `saglik_arayuz/sql/01_tablolar.sql`
   2. `saglik_arayuz/sql/02_ornek_veriler.sql`
   3. `mac_kurulum/03_mac_hazirlik.sql`
4. Üçüncü dosyanın sonunda 14 doktorun listesi çıkar; hepsinin "Parola" sütununda **var** yazmalı.
5. İsteğe bağlı: `saglik_arayuz/sql/08_trigger_denemesi.sql` dosyasını çalıştır. Bir ölçümü güncelleme ve silme denemesi yapar; ikisi de trigger tarafından reddedilir ve ölçüm değişmeden kalır. Sunumda trigger'ı göstermek için kullanabilirsin.

Üçüncü dosya `saglik_app` SQL hesabını oluşturur, uygulama yetkilerini (04) ve giriş yönetimini (06) kurar, doktorlara deneme parolası verir. Parolası `saglik_arayuz/ayarlar.ini` içindekiyle aynıdır; birini değiştirirsen diğerini de değiştir.

01 çalışırken "Satır düzeyi güvenlik kurulu" hatası alırsan eski veritabanını silip baştan başla:

```sql
USE master;
ALTER DATABASE SaglikPlatformu SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
DROP DATABASE SaglikPlatformu;
```

## 2. Arayüzü çalıştır (PyCharm)

1. PyCharm'da **Open** ile `saglik_arayuz` klasörünü aç.
2. Settings → Project → Python Interpreter → Add Interpreter → Add Local Interpreter → Virtualenv → **New**, konum `saglik_arayuz/.venv`.
3. PyCharm `requirements.txt` için paket yüklemeyi önerir: **Install requirements**. Önermezse PyCharm'ın Terminal sekmesinde:
   ```bash
   .venv/bin/pip install -r requirements.txt
   ```
4. `app.py` dosyasına sağ tıkla → **Run 'app'**.
5. Konsolda `Veri tabanı: SQL Server / SaglikPlatformu` ve `Arayüz: http://127.0.0.1:5050` satırları çıkar, tarayıcı kendiliğinden açılır.

PyCharm kullanmadan çalıştırmak istersen Finder'da `baslat_mac.command` dosyasına sağ tıklayıp **Aç** de.

## 3. Giriş

- Doktor numarası: 10–23 arası (ör. 13)
- Parola: `Saglik-Demo-2026`

Giriş yaptıktan sonra "Parolayı değiştir" ekranından parolayı değiştirebilirsin.

## Sık karşılaşılan hatalar

| Hata | Çözüm |
|---|---|
| SQL Server oturum açmayı reddetti | `03_mac_hazirlik.sql` çalıştırılmamış ya da `ayarlar.ini` içindeki şifre değişmiş. 03'ü yeniden çalıştır. |
| SQL Server'a ulaşılamadı | Docker'da konteyner kapalı ya da port 1433 değil. Konteyneri başlat; farklı port kullanıyorsan `ayarlar.ini` içindeki `port` satırını değiştir. |
| SQL Server şeması eksik | 01, 02, 03 dosyalarını sırasıyla yeniden çalıştır. |
| pymssql kurulamadı | Terminalde `brew install freetds` çalıştırıp `.venv/bin/pip install -r requirements.txt` komutunu tekrarla. |
| Doktor numarası veya parola hatalı | 03 dosyasının sonundaki listede doktorun parolası "var" olmalı. Çok fazla hatalı denemede 10 dakika bekle. |
