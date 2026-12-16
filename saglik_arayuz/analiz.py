ANALIZ = [
 dict(no='A1', baslik='Kapanmamış uyarısı en az 3 olan hastalar',
      amac='Doktorun öncelik vermesi gereken hastaları bulur. Uyarı doğrudan ölçüme ya da anomali kaydı üzerinden ölçüme bağlı '
           'olabildiği için ölçüme COALESCE ile ulaşılır. Durumu Açık veya İncelendi olan uyarılar hastaya göre gruplanır, 3’ten az olanlar HAVING ile elenir.',
      sql="""SELECT h.HastaID, h.Ad, h.Soyad,
       COUNT(*) AS KapanmamisUyari,
       SUM(CASE WHEN u.Durum = N'Açık' THEN 1 ELSE 0 END) AS Acik,
       SUM(CASE WHEN u.OlcumID IS NOT NULL THEN 1 ELSE 0 END) AS EsikAsimi,
       SUM(CASE WHEN u.AnomaliID IS NOT NULL THEN 1 ELSE 0 END) AS ModelBulgusu
FROM AcilUyari AS u
LEFT JOIN Anomali AS a ON a.AnomaliID = u.AnomaliID
JOIN SaglikOlcumu AS o ON o.OlcumID = COALESCE(u.OlcumID, a.OlcumID)
JOIN Hasta AS h ON h.HastaID = o.HastaID
WHERE u.Durum IN (N'Açık', N'İncelendi')
GROUP BY h.HastaID, h.Ad, h.Soyad
HAVING COUNT(*) >= 3
ORDER BY KapanmamisUyari DESC, h.HastaID;"""),
 dict(no='A2', baslik='Nabız ortalaması 85 bpm’nin üzerinde olan hastalar',
      amac='Her hastanın nabız ölçümleri gruplanarak ortalama, en düşük ve en yüksek değer hesaplanır. Ortalaması 85 bpm’yi geçen ve '
           'en az 20 ölçümü olan hastalar listelenir; ölçüm sayısı koşulu, birkaç ölçümle yanıltıcı ortalama çıkmasını önler.',
      sql="""SELECT h.HastaID, h.Ad, h.Soyad,
       COUNT(*) AS OlcumSayisi,
       ROUND(AVG(CAST(o.Deger AS FLOAT)), 1) AS Ortalama,
       MIN(o.Deger) AS EnDusuk,
       MAX(o.Deger) AS EnYuksek
FROM SaglikOlcumu AS o
JOIN OlcumTuru AS t ON t.OlcumTuruID = o.OlcumTuruID
JOIN Hasta AS h ON h.HastaID = o.HastaID
WHERE t.TurAdi = N'Nabız'
GROUP BY h.HastaID, h.Ad, h.Soyad
HAVING AVG(CAST(o.Deger AS FLOAT)) > 85 AND COUNT(*) >= 20
ORDER BY Ortalama DESC;"""),
 dict(no='A3', baslik='Ölçümlerinin %10’undan fazlası eşik dışında kalan hasta ve ölçüm türleri',
      amac='Her ölçüm, hastanın kişisel eşiği varsa ona, yoksa ölçüm türünün genel eşiğine göre değerlendirilir (LEFT JOIN HastaEsik ve '
           'COALESCE). Hasta ve tür bazında eşik dışı ölçümlerin oranı hesaplanır, oranı %10’u geçenler listelenir.',
      sql="""SELECT h.HastaID, h.Ad, h.Soyad, t.TurAdi,
       COUNT(*) AS OlcumSayisi,
       SUM(CASE WHEN o.Deger < COALESCE(e.AltEsik, t.AltEsik)
                  OR o.Deger > COALESCE(e.UstEsik, t.UstEsik) THEN 1 ELSE 0 END) AS EsikDisi,
       ROUND(100.0 * SUM(CASE WHEN o.Deger < COALESCE(e.AltEsik, t.AltEsik)
                                OR o.Deger > COALESCE(e.UstEsik, t.UstEsik) THEN 1 ELSE 0 END) / COUNT(*), 1) AS YuzdeOran,
       CASE WHEN MAX(e.HastaID) IS NULL THEN N'Genel' ELSE N'Kişisel' END AS EsikTipi
FROM SaglikOlcumu AS o
JOIN Hasta AS h ON h.HastaID = o.HastaID
JOIN OlcumTuru AS t ON t.OlcumTuruID = o.OlcumTuruID
LEFT JOIN HastaEsik AS e ON e.HastaID = o.HastaID AND e.OlcumTuruID = o.OlcumTuruID
GROUP BY h.HastaID, h.Ad, h.Soyad, t.TurAdi
HAVING 100.0 * SUM(CASE WHEN o.Deger < COALESCE(e.AltEsik, t.AltEsik)
                          OR o.Deger > COALESCE(e.UstEsik, t.UstEsik) THEN 1 ELSE 0 END) / COUNT(*) > 10
ORDER BY YuzdeOran DESC, h.HastaID;"""),
 dict(no='A4', baslik='Takip ettiği hastalarda en az 8 kapanmamış uyarı bulunan doktorlar',
      amac='Doktorlar HastaDoktor üzerinden hastalarına, hastalar ölçümleri üzerinden uyarılarına bağlanır. Her doktor için takip ettiği '
           'hasta sayısı ve bu hastalardaki kapanmamış (Açık veya İncelendi) uyarı sayısı hesaplanır; iş yükü yüksek doktorlar HAVING ile seçilir.',
      sql="""SELECT d.DoktorID, d.Ad, d.Soyad, z.UzmanlikAdi,
       COUNT(DISTINCT x.HastaID) AS HastaSayisi,
       COUNT(DISTINCT u.UyariID) AS KapanmamisUyari
FROM Doktor AS d
JOIN Uzmanlik AS z ON z.UzmanlikID = d.UzmanlikID
JOIN HastaDoktor AS x ON x.DoktorID = d.DoktorID
JOIN SaglikOlcumu AS o ON o.HastaID = x.HastaID
LEFT JOIN Anomali AS a ON a.OlcumID = o.OlcumID
JOIN AcilUyari AS u ON u.OlcumID = o.OlcumID OR u.AnomaliID = a.AnomaliID
WHERE u.Durum IN (N'Açık', N'İncelendi')
GROUP BY d.DoktorID, d.Ad, d.Soyad, z.UzmanlikAdi
HAVING COUNT(DISTINCT u.UyariID) >= 8
ORDER BY KapanmamisUyari DESC;"""),
 dict(no='A5', baslik='En az 15 hastası olan uzmanlık alanları',
      amac='Uzmanlık alanları doktorlar ve atamalar üzerinden hastalara bağlanır. Her uzmanlıktaki doktor sayısı ve takip edilen farklı '
           'hasta sayısı bulunur; aynı hasta aynı uzmanlıktan iki doktora atanmış olabileceği için COUNT(DISTINCT) kullanılır.',
      sql="""SELECT z.UzmanlikID, z.UzmanlikAdi,
       COUNT(DISTINCT d.DoktorID) AS DoktorSayisi,
       COUNT(DISTINCT x.HastaID) AS HastaSayisi,
       COUNT(*) AS AtamaSayisi
FROM Uzmanlik AS z
JOIN Doktor AS d ON d.UzmanlikID = z.UzmanlikID
JOIN HastaDoktor AS x ON x.DoktorID = d.DoktorID
GROUP BY z.UzmanlikID, z.UzmanlikAdi
HAVING COUNT(DISTINCT x.HastaID) >= 15
ORDER BY HastaSayisi DESC;"""),
 dict(no='A6', baslik='Model sürümü ve ölçüm türüne göre anomali bulguları',
      amac='Anomali kayıtları ölçüm ve ölçüm türüyle birleştirilerek her model sürümünün hangi türde kaç bulgu ürettiği ve ortalama güven '
           'skoru hesaplanır. En az 3 bulgusu olan gruplar listelenir; böylece modellerin hangi türde daha çok çalıştığı karşılaştırılır.',
      sql="""SELECT a.ModelSurumu, t.TurAdi,
       COUNT(*) AS BulguSayisi,
       COUNT(DISTINCT o.HastaID) AS HastaSayisi,
       ROUND(AVG(CAST(a.GuvenSkoru AS FLOAT)), 3) AS OrtalamaSkor,
       MAX(a.GuvenSkoru) AS EnYuksekSkor
FROM Anomali AS a
JOIN SaglikOlcumu AS o ON o.OlcumID = a.OlcumID
JOIN OlcumTuru AS t ON t.OlcumTuruID = o.OlcumTuruID
GROUP BY a.ModelSurumu, t.TurAdi
HAVING COUNT(*) >= 3
ORDER BY a.ModelSurumu, BulguSayisi DESC;"""),
]


TARAMA_MODEL = 'istatistik-z-v1'
TARAMA_SQL = """WITH Istatistik AS (
    SELECT HastaID, OlcumTuruID,
           COUNT(*) AS N,
           AVG(CAST(Deger AS FLOAT)) AS Ortalama,
           AVG(CAST(Deger AS FLOAT) * CAST(Deger AS FLOAT)) - AVG(CAST(Deger AS FLOAT)) * AVG(CAST(Deger AS FLOAT)) AS Varyans
    FROM SaglikOlcumu
    GROUP BY HastaID, OlcumTuruID
    HAVING COUNT(*) >= 20
)
SELECT o.OlcumID, o.HastaID, h.Ad, h.Soyad, t.TurAdi, t.Birim, o.OlcumZamani, o.Deger,
       i.Ortalama, i.Varyans, i.N
FROM SaglikOlcumu AS o
JOIN Istatistik AS i ON i.HastaID = o.HastaID AND i.OlcumTuruID = o.OlcumTuruID
JOIN Hasta AS h ON h.HastaID = o.HastaID
JOIN OlcumTuru AS t ON t.OlcumTuruID = o.OlcumTuruID
WHERE i.Varyans > 0
  AND (CAST(o.Deger AS FLOAT) - i.Ortalama) * (CAST(o.Deger AS FLOAT) - i.Ortalama) > 9 * i.Varyans
  AND NOT EXISTS (SELECT 1 FROM Anomali AS a WHERE a.OlcumID = o.OlcumID AND a.ModelSurumu = ?)
ORDER BY o.OlcumZamani"""
