USE [$(VTYS_DB_NAME)];
GO
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name=N'guvenlik')
    EXEC(N'CREATE SCHEMA guvenlik AUTHORIZATION dbo');
IF DATABASE_PRINCIPAL_ID(N'saglik_doktor') IS NULL CREATE ROLE saglik_doktor;
IF OBJECT_ID(N'guvenlik.DoktorSqlKimligi', N'U') IS NULL
    CREATE TABLE guvenlik.DoktorSqlKimligi (
        KullaniciSid varbinary(85) NOT NULL PRIMARY KEY,
        DoktorID int NOT NULL REFERENCES dbo.Doktor(DoktorID)
    );
GO
CREATE FUNCTION guvenlik.DoktorKapsami(@DoktorID int)
RETURNS TABLE WITH SCHEMABINDING AS
RETURN SELECT 1 AS Izin WHERE USER_NAME() = N'dbo'
    OR EXISTS (SELECT 1 FROM guvenlik.DoktorSqlKimligi AS k
               WHERE k.KullaniciSid = SUSER_SID() AND k.DoktorID = @DoktorID);
GO
CREATE FUNCTION guvenlik.HastaKapsami(@HastaID int)
RETURNS TABLE WITH SCHEMABINDING AS
RETURN SELECT 1 AS Izin WHERE USER_NAME() = N'dbo'
    OR EXISTS (SELECT 1 FROM dbo.HastaDoktor AS a
               JOIN guvenlik.DoktorSqlKimligi AS k ON k.DoktorID = a.DoktorID
               WHERE a.HastaID = @HastaID AND k.KullaniciSid = SUSER_SID());
GO
CREATE FUNCTION guvenlik.OlcumKapsami(@OlcumID bigint)
RETURNS TABLE WITH SCHEMABINDING AS
RETURN SELECT 1 AS Izin WHERE USER_NAME() = N'dbo'
    OR EXISTS (SELECT 1 FROM dbo.SaglikOlcumu AS o
               CROSS APPLY guvenlik.HastaKapsami(o.HastaID) AS k
               WHERE o.OlcumID = @OlcumID);
GO
CREATE FUNCTION guvenlik.UyariKapsami(@OlcumID bigint, @AnomaliID bigint)
RETURNS TABLE WITH SCHEMABINDING AS
RETURN SELECT 1 AS Izin WHERE USER_NAME() = N'dbo'
    OR EXISTS (SELECT 1 FROM guvenlik.OlcumKapsami(@OlcumID))
    OR EXISTS (SELECT 1 FROM dbo.Anomali AS a
               CROSS APPLY guvenlik.OlcumKapsami(a.OlcumID) AS k WHERE a.AnomaliID = @AnomaliID);
GO
CREATE SECURITY POLICY guvenlik.DoktorHastaPolitikasi
    ADD FILTER PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.Hasta,
    ADD BLOCK PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.Hasta AFTER INSERT,
    ADD BLOCK PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.Hasta AFTER UPDATE,
    ADD FILTER PREDICATE guvenlik.DoktorKapsami(DoktorID) ON dbo.HastaDoktor,
    ADD FILTER PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.HastaEsik,
    ADD BLOCK PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.HastaEsik AFTER INSERT,
    ADD BLOCK PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.HastaEsik AFTER UPDATE,
    ADD FILTER PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.SaglikOlcumu,
    ADD BLOCK PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.SaglikOlcumu AFTER INSERT,
    ADD BLOCK PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.SaglikOlcumu AFTER UPDATE,
    ADD FILTER PREDICATE guvenlik.OlcumKapsami(OlcumID) ON dbo.Anomali,
    ADD BLOCK PREDICATE guvenlik.OlcumKapsami(OlcumID) ON dbo.Anomali AFTER INSERT,
    ADD BLOCK PREDICATE guvenlik.OlcumKapsami(OlcumID) ON dbo.Anomali AFTER UPDATE,
    ADD FILTER PREDICATE guvenlik.UyariKapsami(OlcumID, AnomaliID) ON dbo.AcilUyari,
    ADD BLOCK PREDICATE guvenlik.UyariKapsami(OlcumID, AnomaliID) ON dbo.AcilUyari AFTER INSERT,
    ADD BLOCK PREDICATE guvenlik.UyariKapsami(OlcumID, AnomaliID) ON dbo.AcilUyari AFTER UPDATE,
    ADD FILTER PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.DenetimLogu,
    ADD BLOCK PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.DenetimLogu AFTER INSERT,
    ADD BLOCK PREDICATE guvenlik.HastaKapsami(HastaID) ON dbo.DenetimLogu AFTER UPDATE
WITH (STATE = ON, SCHEMABINDING = ON);

GRANT SELECT ON dbo.Hasta TO saglik_doktor;
GRANT SELECT ON dbo.HastaDoktor TO saglik_doktor;
GRANT SELECT ON dbo.HastaEsik TO saglik_doktor;
GRANT SELECT, INSERT ON dbo.SaglikOlcumu TO saglik_doktor;
GRANT SELECT ON dbo.Anomali TO saglik_doktor;
GRANT SELECT ON dbo.AcilUyari TO saglik_doktor;
GRANT SELECT ON dbo.DenetimLogu TO saglik_doktor;
GRANT SELECT ON dbo.vw_UyariDetay TO saglik_doktor;

DENY INSERT, UPDATE, DELETE ON dbo.HastaDoktor TO saglik_doktor;
DENY INSERT, UPDATE, DELETE ON dbo.HastaDoktor TO saglik_uygulama;
DENY SELECT, INSERT, UPDATE, DELETE ON guvenlik.DoktorSqlKimligi TO saglik_uygulama, saglik_doktor;
GRANT SELECT ON dbo.Uzmanlik TO saglik_doktor;
GRANT SELECT ON dbo.OlcumTuru TO saglik_doktor;
GRANT SELECT ON dbo.Doktor (DoktorID, Ad, Soyad, UzmanlikID) TO saglik_doktor;
GRANT DELETE ON dbo.Hasta TO saglik_doktor;
GRANT UPDATE ON dbo.Hasta (Telefon) TO saglik_doktor;
GRANT INSERT, UPDATE, DELETE ON dbo.HastaEsik TO saglik_doktor;
GRANT INSERT ON dbo.Anomali TO saglik_doktor;
GRANT INSERT ON dbo.AcilUyari TO saglik_doktor;
GRANT UPDATE ON dbo.AcilUyari (Durum) TO saglik_doktor;
GRANT INSERT ON dbo.DenetimLogu TO saglik_doktor;
DECLARE @Hasta bigint = (SELECT COALESCE(MAX(CONVERT(bigint, HastaID)), 0) + 1 FROM dbo.Hasta);
DECLARE @sequence_sql nvarchar(4000) = N'CREATE SEQUENCE guvenlik.HastaNumara AS int START WITH ' + CONVERT(nvarchar(20), @Hasta);
EXEC sp_executesql @sequence_sql;
GRANT UPDATE ON OBJECT::guvenlik.HastaNumara TO saglik_doktor;
DECLARE @SaglikOlcumu bigint = (SELECT COALESCE(MAX(CONVERT(bigint, OlcumID)), 0) + 1 FROM dbo.SaglikOlcumu);
SET @sequence_sql = N'CREATE SEQUENCE guvenlik.SaglikOlcumuNumara AS bigint START WITH ' + CONVERT(nvarchar(20), @SaglikOlcumu);
EXEC sp_executesql @sequence_sql;
GRANT UPDATE ON OBJECT::guvenlik.SaglikOlcumuNumara TO saglik_doktor;
DECLARE @AcilUyari bigint = (SELECT COALESCE(MAX(CONVERT(bigint, UyariID)), 0) + 1 FROM dbo.AcilUyari);
SET @sequence_sql = N'CREATE SEQUENCE guvenlik.AcilUyariNumara AS bigint START WITH ' + CONVERT(nvarchar(20), @AcilUyari);
EXEC sp_executesql @sequence_sql;
GRANT UPDATE ON OBJECT::guvenlik.AcilUyariNumara TO saglik_doktor;
DECLARE @Anomali bigint = (SELECT COALESCE(MAX(CONVERT(bigint, AnomaliID)), 0) + 1 FROM dbo.Anomali);
SET @sequence_sql = N'CREATE SEQUENCE guvenlik.AnomaliNumara AS bigint START WITH ' + CONVERT(nvarchar(20), @Anomali);
EXEC sp_executesql @sequence_sql;
GRANT UPDATE ON OBJECT::guvenlik.AnomaliNumara TO saglik_doktor;
DECLARE @DenetimLogu bigint = (SELECT COALESCE(MAX(CONVERT(bigint, LogID)), 0) + 1 FROM dbo.DenetimLogu);
SET @sequence_sql = N'CREATE SEQUENCE guvenlik.DenetimLoguNumara AS bigint START WITH ' + CONVERT(nvarchar(20), @DenetimLogu);
EXEC sp_executesql @sequence_sql;
GRANT UPDATE ON OBJECT::guvenlik.DenetimLoguNumara TO saglik_doktor;
GO
CREATE PROCEDURE guvenlik.PolitikaDurumu
WITH EXECUTE AS OWNER AS
BEGIN
    SET NOCOUNT ON;
    SELECT CONVERT(int, is_enabled) AS Etkin FROM sys.security_policies
    WHERE object_id = OBJECT_ID(N'guvenlik.DoktorHastaPolitikasi');
END;
GO
CREATE PROCEDURE guvenlik.KendiDoktorKimligi
WITH EXECUTE AS OWNER AS
BEGIN
    SET NOCOUNT ON;
    SELECT DoktorID FROM guvenlik.DoktorSqlKimligi WHERE KullaniciSid = SUSER_SID(ORIGINAL_LOGIN());
END;
GO
CREATE PROCEDURE guvenlik.HastaOlustur
    @Ad nvarchar(50), @Soyad nvarchar(50), @DogumTarihi date, @Telefon nvarchar(20)
WITH EXECUTE AS OWNER AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @doktor int = (SELECT DoktorID FROM guvenlik.DoktorSqlKimligi WHERE KullaniciSid = SUSER_SID(ORIGINAL_LOGIN()));
    IF @doktor IS NULL THROW 50010, 'Doctor identity required.', 1;
    DECLARE @hasta int = NEXT VALUE FOR guvenlik.HastaNumara;
    BEGIN TRANSACTION;
    INSERT dbo.Hasta (HastaID,Ad,Soyad,DogumTarihi,Telefon) VALUES (@hasta,@Ad,@Soyad,@DogumTarihi,@Telefon);
    INSERT dbo.HastaDoktor (HastaID,DoktorID) VALUES (@hasta,@doktor);
    COMMIT;
    SELECT @hasta AS HastaID;
END;
GO
CREATE PROCEDURE guvenlik.HastaAtamasiniDegistir
    @HastaID int, @DoktorID int, @Sil bit
WITH EXECUTE AS OWNER AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @doktor int = (SELECT DoktorID FROM guvenlik.DoktorSqlKimligi WHERE KullaniciSid = SUSER_SID(ORIGINAL_LOGIN()));
    IF @doktor IS NULL OR @doktor = @DoktorID THROW 50010, 'Invalid doctor assignment.', 1;
    BEGIN TRANSACTION;
    IF NOT EXISTS (SELECT 1 FROM dbo.HastaDoktor WITH (UPDLOCK,HOLDLOCK) WHERE HastaID=@HastaID AND DoktorID=@doktor)
        THROW 50011, 'Patient access denied.', 1;
    IF @Sil=1
        DELETE dbo.HastaDoktor WHERE HastaID=@HastaID AND DoktorID=@DoktorID;
    ELSE
        INSERT dbo.HastaDoktor (HastaID,DoktorID) VALUES (@HastaID,@DoktorID);
    COMMIT;
END;
GO
CREATE PROCEDURE guvenlik.HastaAtamalariniOku @HastaID int
WITH EXECUTE AS OWNER AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @doktor int = (SELECT DoktorID FROM guvenlik.DoktorSqlKimligi WHERE KullaniciSid = SUSER_SID(ORIGINAL_LOGIN()));
    SELECT d.DoktorID, d.Ad, d.Soyad, u.UzmanlikAdi, x.AtamaTarihi
    FROM dbo.HastaDoktor x JOIN dbo.Doktor d ON d.DoktorID=x.DoktorID
    JOIN dbo.Uzmanlik u ON u.UzmanlikID=d.UzmanlikID
    WHERE x.HastaID=@HastaID AND EXISTS
        (SELECT 1 FROM dbo.HastaDoktor WHERE HastaID=@HastaID AND DoktorID=@doktor)
    ORDER BY x.AtamaTarihi;
END;
GO
GRANT EXECUTE ON guvenlik.PolitikaDurumu TO saglik_uygulama;
GRANT EXECUTE ON guvenlik.KendiDoktorKimligi TO saglik_doktor;
GRANT EXECUTE ON guvenlik.HastaOlustur TO saglik_doktor;
GRANT EXECUTE ON guvenlik.HastaAtamasiniDegistir TO saglik_doktor;
GRANT EXECUTE ON guvenlik.HastaAtamalariniOku TO saglik_doktor;
COMMIT;
GO
