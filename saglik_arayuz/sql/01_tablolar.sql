IF DB_ID(N'SaglikPlatformu') IS NULL CREATE DATABASE SaglikPlatformu;
GO
USE SaglikPlatformu;
GO
IF OBJECT_ID(N'guvenlik.DoktorHastaPolitikasi', N'SP') IS NOT NULL OR OBJECT_ID(N'guvenlik.DoktorSqlKimligi', N'U') IS NOT NULL
BEGIN
    RAISERROR(N'Satır düzeyi güvenlik kurulu; tablolar yeniden kurulmadı.', 16, 1);
    SET NOEXEC ON;
END;
GO
IF OBJECT_ID(N'dbo.vw_UyariDetay', N'V') IS NOT NULL DROP VIEW dbo.vw_UyariDetay;
IF OBJECT_ID(N'dbo.DenetimLogu', N'U') IS NOT NULL DROP TABLE dbo.DenetimLogu;
IF OBJECT_ID(N'dbo.AcilUyari', N'U') IS NOT NULL DROP TABLE dbo.AcilUyari;
IF OBJECT_ID(N'dbo.Anomali', N'U') IS NOT NULL DROP TABLE dbo.Anomali;
IF OBJECT_ID(N'dbo.SaglikOlcumu', N'U') IS NOT NULL DROP TABLE dbo.SaglikOlcumu;
IF OBJECT_ID(N'dbo.HastaEsik', N'U') IS NOT NULL DROP TABLE dbo.HastaEsik;
IF OBJECT_ID(N'dbo.OlcumTuru', N'U') IS NOT NULL DROP TABLE dbo.OlcumTuru;
IF OBJECT_ID(N'dbo.HastaDoktor', N'U') IS NOT NULL DROP TABLE dbo.HastaDoktor;
IF OBJECT_ID(N'dbo.Hasta', N'U') IS NOT NULL DROP TABLE dbo.Hasta;
IF OBJECT_ID(N'dbo.Doktor', N'U') IS NOT NULL DROP TABLE dbo.Doktor;
IF OBJECT_ID(N'dbo.Uzmanlik', N'U') IS NOT NULL DROP TABLE dbo.Uzmanlik;
GO
CREATE TABLE dbo.Uzmanlik (
    UzmanlikID INT NOT NULL,
    UzmanlikAdi NVARCHAR(80) NOT NULL CONSTRAINT UQ_Uzmanlik_UzmanlikAdi UNIQUE,
    CONSTRAINT PK_Uzmanlik PRIMARY KEY (UzmanlikID)
);
GO
CREATE TABLE dbo.Doktor (
    DoktorID INT NOT NULL,
    Ad NVARCHAR(80) NOT NULL,
    Soyad NVARCHAR(50) NOT NULL,
    UzmanlikID INT NOT NULL CONSTRAINT FK_Doktor_Uzmanlik REFERENCES dbo.Uzmanlik(UzmanlikID),
    ParolaHash NVARCHAR(255) NULL,
    CONSTRAINT PK_Doktor PRIMARY KEY (DoktorID)
);
GO
CREATE TABLE dbo.Hasta (
    HastaID INT NOT NULL,
    Ad NVARCHAR(50) NOT NULL,
    Soyad NVARCHAR(50) NOT NULL,
    DogumTarihi DATE NOT NULL CONSTRAINT CK_Hasta_DogumTarihi CHECK (DogumTarihi <= CONVERT(date, GETDATE())),
    Telefon NVARCHAR(20) NULL,
    CONSTRAINT PK_Hasta PRIMARY KEY (HastaID)
);
GO
CREATE TABLE dbo.HastaDoktor (
    HastaID INT NOT NULL CONSTRAINT FK_HastaDoktor_Hasta REFERENCES dbo.Hasta(HastaID),
    DoktorID INT NOT NULL CONSTRAINT FK_HastaDoktor_Doktor REFERENCES dbo.Doktor(DoktorID),
    AtamaTarihi DATE NOT NULL CONSTRAINT DF_HastaDoktor_AtamaTarihi DEFAULT (CAST(GETDATE() AS date)),
    CONSTRAINT PK_HastaDoktor PRIMARY KEY (HastaID, DoktorID)
);
GO
CREATE TABLE dbo.OlcumTuru (
    OlcumTuruID INT NOT NULL,
    TurAdi NVARCHAR(50) NOT NULL CONSTRAINT UQ_OlcumTuru_TurAdi UNIQUE,
    Birim NVARCHAR(20) NOT NULL,
    CONSTRAINT PK_OlcumTuru PRIMARY KEY (OlcumTuruID)
);
GO
ALTER TABLE dbo.OlcumTuru ADD
    AltEsik DECIMAL(8,2) NULL,
    UstEsik DECIMAL(8,2) NULL;
GO
ALTER TABLE dbo.OlcumTuru ADD CONSTRAINT CK_OlcumTuru_Esik
    CHECK (AltEsik IS NULL OR UstEsik IS NULL OR AltEsik < UstEsik);
GO
CREATE TABLE dbo.HastaEsik (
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
);
GO
CREATE TABLE dbo.SaglikOlcumu (
    OlcumID BIGINT NOT NULL,
    HastaID INT NOT NULL CONSTRAINT FK_SaglikOlcumu_Hasta REFERENCES dbo.Hasta(HastaID),
    OlcumTuruID INT NOT NULL CONSTRAINT FK_SaglikOlcumu_OlcumTuru REFERENCES dbo.OlcumTuru(OlcumTuruID),
    OlcumZamani DATETIME2(0) NOT NULL CONSTRAINT DF_SaglikOlcumu_OlcumZamani DEFAULT (SYSDATETIME()),
    Deger DECIMAL(12,4) NOT NULL CONSTRAINT CK_SaglikOlcumu_Deger CHECK (Deger > 0),
    CONSTRAINT PK_SaglikOlcumu PRIMARY KEY (OlcumID)
);
GO
CREATE TABLE dbo.Anomali (
    AnomaliID BIGINT NOT NULL,
    OlcumID BIGINT NOT NULL CONSTRAINT FK_Anomali_SaglikOlcumu REFERENCES dbo.SaglikOlcumu(OlcumID),
    ModelSurumu NVARCHAR(40) NOT NULL,
    GuvenSkoru DECIMAL(5,4) NOT NULL CONSTRAINT CK_Anomali_GuvenSkoru CHECK (GuvenSkoru BETWEEN 0 AND 1),
    TespitZamani DATETIME2(0) NOT NULL CONSTRAINT DF_Anomali_TespitZamani DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_Anomali PRIMARY KEY (AnomaliID)
);
GO
CREATE TABLE dbo.AcilUyari (
    UyariID BIGINT NOT NULL,
    OlcumID BIGINT NULL CONSTRAINT FK_AcilUyari_SaglikOlcumu REFERENCES dbo.SaglikOlcumu(OlcumID),
    AnomaliID BIGINT NULL CONSTRAINT FK_AcilUyari_Anomali REFERENCES dbo.Anomali(AnomaliID),
    Durum NVARCHAR(20) NOT NULL CONSTRAINT CK_AcilUyari_Durum CHECK (Durum IN (N'Açık', N'İncelendi', N'Kapandı')) CONSTRAINT DF_AcilUyari_Durum DEFAULT (N'Açık'),
    OlusturmaZamani DATETIME2(0) NOT NULL CONSTRAINT DF_AcilUyari_OlusturmaZamani DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_AcilUyari PRIMARY KEY (UyariID),
    CONSTRAINT CK_AcilUyari_Kaynak CHECK ((OlcumID IS NULL AND AnomaliID IS NOT NULL) OR (OlcumID IS NOT NULL AND AnomaliID IS NULL))
);
GO
CREATE TABLE dbo.DenetimLogu (
    LogID BIGINT NOT NULL,
    HastaID INT NOT NULL CONSTRAINT FK_DenetimLogu_Hasta REFERENCES dbo.Hasta(HastaID),
    DoktorID INT NOT NULL CONSTRAINT FK_DenetimLogu_Doktor REFERENCES dbo.Doktor(DoktorID),
    Islem NVARCHAR(100) NOT NULL,
    IslemZamani DATETIME2(0) NOT NULL CONSTRAINT DF_DenetimLogu_IslemZamani DEFAULT (SYSDATETIME()),
    CONSTRAINT PK_DenetimLogu PRIMARY KEY (LogID)
);
GO
CREATE INDEX IX_SaglikOlcumu_Hasta_Tur_Zaman ON dbo.SaglikOlcumu (HastaID, OlcumTuruID, OlcumZamani);
GO
CREATE VIEW dbo.vw_UyariDetay AS
SELECT u.UyariID, u.Durum, u.OlusturmaZamani,
       CASE WHEN u.OlcumID IS NOT NULL THEN N'Eşik aşımı' ELSE N'Model bulgusu' END AS Kaynak,
       u.AnomaliID, a.ModelSurumu, a.GuvenSkoru,
       o.OlcumID, o.OlcumZamani, o.Deger, t.OlcumTuruID, t.TurAdi, t.Birim,
       h.HastaID, h.Ad, h.Soyad
FROM dbo.AcilUyari AS u
LEFT JOIN dbo.Anomali AS a ON a.AnomaliID = u.AnomaliID
JOIN dbo.SaglikOlcumu AS o ON o.OlcumID = COALESCE(u.OlcumID, a.OlcumID)
JOIN dbo.OlcumTuru AS t ON t.OlcumTuruID = o.OlcumTuruID
JOIN dbo.Hasta AS h ON h.HastaID = o.HastaID;
GO
CREATE TRIGGER dbo.TR_SaglikOlcumu_Degistirilemez
ON dbo.SaglikOlcumu
INSTEAD OF UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM deleted)
        THROW 50010, N'Ölçüm kayıtları değiştirilemez veya silinemez; hatalı ölçüm için yeni ölçüm girilir.', 1;
END;
GO
SET NOEXEC OFF;
GO
