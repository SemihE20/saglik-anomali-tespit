USE [SaglikPlatformu];
GO

SELECT h.HastaID, h.Ad, h.Soyad,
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
ORDER BY KapanmamisUyari DESC, h.HastaID;
GO

SELECT h.HastaID, h.Ad, h.Soyad,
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
ORDER BY Ortalama DESC;
GO

SELECT h.HastaID, h.Ad, h.Soyad, t.TurAdi,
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
ORDER BY YuzdeOran DESC, h.HastaID;
GO

SELECT d.DoktorID, d.Ad, d.Soyad, z.UzmanlikAdi,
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
ORDER BY KapanmamisUyari DESC;
GO

SELECT z.UzmanlikID, z.UzmanlikAdi,
       COUNT(DISTINCT d.DoktorID) AS DoktorSayisi,
       COUNT(DISTINCT x.HastaID) AS HastaSayisi,
       COUNT(*) AS AtamaSayisi
FROM Uzmanlik AS z
JOIN Doktor AS d ON d.UzmanlikID = z.UzmanlikID
JOIN HastaDoktor AS x ON x.DoktorID = d.DoktorID
GROUP BY z.UzmanlikID, z.UzmanlikAdi
HAVING COUNT(DISTINCT x.HastaID) >= 15
ORDER BY HastaSayisi DESC;
GO

SELECT Kaynak, COUNT(*) AS UyariSayisi FROM dbo.vw_UyariDetay GROUP BY Kaynak ORDER BY Kaynak;
GO

EXEC guvenlik.PolitikaDurumu;
GO
