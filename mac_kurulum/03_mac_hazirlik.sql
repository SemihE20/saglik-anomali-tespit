USE master;
GO
IF SUSER_ID(N'saglik_app') IS NULL
    CREATE LOGIN [saglik_app] WITH PASSWORD = N'Saglik_2IQnnlcbuXZQCylf9!', CHECK_POLICY = ON;
ELSE
    ALTER LOGIN [saglik_app] WITH PASSWORD = N'Saglik_2IQnnlcbuXZQCylf9!';
GO
USE [SaglikPlatformu];
GO
IF USER_ID(N'saglik_app') IS NULL CREATE USER [saglik_app] FOR LOGIN [saglik_app];
IF DATABASE_PRINCIPAL_ID(N'saglik_uygulama') IS NULL CREATE ROLE [saglik_uygulama];
IF IS_ROLEMEMBER(N'saglik_uygulama', N'saglik_app') = 0
    ALTER ROLE [saglik_uygulama] ADD MEMBER [saglik_app];

GRANT SELECT ON dbo.Uzmanlik TO [saglik_uygulama];
GRANT SELECT ON dbo.Doktor TO [saglik_uygulama];
GRANT SELECT ON dbo.OlcumTuru TO [saglik_uygulama];
GRANT SELECT ON dbo.vw_UyariDetay TO [saglik_uygulama];
GRANT SELECT, INSERT, DELETE ON dbo.Hasta TO [saglik_uygulama];
GRANT UPDATE ON dbo.Hasta (Telefon) TO [saglik_uygulama];
GRANT SELECT, INSERT, DELETE ON dbo.HastaDoktor TO [saglik_uygulama];
GRANT SELECT, INSERT, UPDATE, DELETE ON dbo.HastaEsik TO [saglik_uygulama];
GRANT SELECT, INSERT ON dbo.SaglikOlcumu TO [saglik_uygulama];
GRANT SELECT, INSERT ON dbo.Anomali TO [saglik_uygulama];
GRANT SELECT, INSERT ON dbo.AcilUyari TO [saglik_uygulama];
GRANT UPDATE ON dbo.AcilUyari (Durum) TO [saglik_uygulama];
GRANT SELECT, INSERT ON dbo.DenetimLogu TO [saglik_uygulama];
GO
USE [SaglikPlatformu];
GO
IF OBJECT_ID(N'dbo.GirisDenemesi', N'U') IS NULL
    CREATE TABLE dbo.GirisDenemesi (
        Anahtar varchar(90) PRIMARY KEY,
        Baslangic datetime2(0) NOT NULL,
        Sayi int NOT NULL
    );
GO
IF OBJECT_ID(N'dbo.ParolaYazmaYetkisi', N'U') IS NULL
    CREATE TABLE dbo.ParolaYazmaYetkisi (
        Kimlik tinyint PRIMARY KEY CHECK (Kimlik = 1),
        AnahtarHash binary(32) NOT NULL
    );
GO
CREATE OR ALTER PROCEDURE dbo.GirisHakkiAyir
    @istemci varchar(70), @doktor int
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @simdi datetime2(0) = SYSUTCDATETIME();
    DECLARE @sinir datetime2(0) = DATEADD(minute, -10, @simdi);
    DECLARE @ip varchar(90) = CONCAT('ip:', @istemci);
    DECLARE @hesap varchar(90) = CONCAT('hesap:', @doktor);
    DECLARE @izin int = 0;
    BEGIN TRANSACTION;
    IF NOT EXISTS (SELECT 1 FROM dbo.GirisDenemesi WITH (UPDLOCK, HOLDLOCK) WHERE Anahtar = @ip)
        INSERT dbo.GirisDenemesi VALUES (@ip, @simdi, 0);
    UPDATE dbo.GirisDenemesi SET Sayi = 0, Baslangic = @simdi WHERE Anahtar = @ip AND Baslangic <= @sinir;
    IF EXISTS (SELECT 1 FROM dbo.GirisDenemesi WHERE Anahtar = @ip AND Sayi < 30)
    BEGIN
        UPDATE dbo.GirisDenemesi SET Sayi = Sayi + 1 WHERE Anahtar = @ip;
        IF EXISTS (SELECT 1 FROM dbo.Doktor WHERE DoktorID = @doktor)
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM dbo.GirisDenemesi WITH (UPDLOCK, HOLDLOCK) WHERE Anahtar = @hesap)
                INSERT dbo.GirisDenemesi VALUES (@hesap, @simdi, 0);
            UPDATE dbo.GirisDenemesi SET Sayi = 0, Baslangic = @simdi WHERE Anahtar = @hesap AND Baslangic <= @sinir;
            UPDATE dbo.GirisDenemesi SET Sayi = Sayi + 1 WHERE Anahtar = @hesap AND Sayi < 8;
            IF @@ROWCOUNT = 1 SET @izin = 1;
        END
        ELSE SET @izin = 1;
    END;
    COMMIT;
    SELECT @izin AS Izin;
END;
GO
CREATE OR ALTER PROCEDURE dbo.DoktorParolasiDegistir
    @doktor int, @eski_hash nvarchar(255), @yeni_hash nvarchar(255), @anahtar varchar(128)
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (SELECT 1 FROM dbo.ParolaYazmaYetkisi WHERE Kimlik = 1
                   AND AnahtarHash = HASHBYTES('SHA2_256', @anahtar))
        THROW 50003, 'Password change permission denied.', 1;
    UPDATE dbo.Doktor SET ParolaHash = @yeni_hash
    WHERE DoktorID = @doktor AND ParolaHash COLLATE Latin1_General_100_BIN2 = @eski_hash;
    SELECT @@ROWCOUNT AS Degisen;
END;
GO
CREATE OR ALTER PROCEDURE dbo.GirisSayaciniSifirla
    @doktor int
AS
BEGIN
    SET NOCOUNT ON;
    DELETE FROM dbo.GirisDenemesi WHERE Anahtar = CONCAT('hesap:', @doktor);
END;
GO
GRANT EXECUTE ON dbo.GirisSayaciniSifirla TO [saglik_uygulama];
GRANT EXECUTE ON dbo.GirisHakkiAyir TO [saglik_uygulama];
GRANT EXECUTE ON dbo.DoktorParolasiDegistir TO [saglik_uygulama];
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'dbo.GirisDenemesi')
               AND name = N'IX_GirisDenemesi_Baslangic')
    CREATE INDEX IX_GirisDenemesi_Baslangic ON dbo.GirisDenemesi (Baslangic);
GO
CREATE OR ALTER PROCEDURE dbo.EskiGirisDenemeleriniTemizle
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @son datetime2(0) = DATEADD(day, -1, SYSUTCDATETIME());
    DECLARE @silinen int = 0, @adet int = 1;
    WHILE @adet > 0
    BEGIN
        DELETE TOP (1000) FROM dbo.GirisDenemesi WHERE Baslangic < @son;
        SET @adet = @@ROWCOUNT;
        SET @silinen += @adet;
    END;
    SELECT @silinen AS SilinenGirisDenemesi;
END;
GO
USE SaglikPlatformu;
GO
DELETE FROM dbo.ParolaYazmaYetkisi;
INSERT INTO dbo.ParolaYazmaYetkisi (Kimlik, AnahtarHash) VALUES (1, 0xF4163B8291C7A4C0ECF63F5176C2B9B6A9F2D76230B40A8EAC2694513695AFDE);
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$IuZiMxe7N6UQPo2f$cfc384eff2c96a939e918e672ded69e897beff54f61378909771b0367ecd16b781c48b37b6132f8f56d9b396f7864e77d0c4c894eed2b8130055a21b3865d0ad' WHERE DoktorID = 10;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$buii4om2gsO5Kcpk$bdcdd3bb59bd9fcca546c29406bbbfc01df0526d949ce12d31f3daf1224259fba30f66d6cacb157ce6f5a723ba7acb73819cacaf8e2a4b861eb4abf8f93d8b8d' WHERE DoktorID = 11;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$tr3YGacoK41ulbDk$fe211fd7717356b7a28550f67a5acb32f96f3d978c8853f7c07bd625f3c4a0dfbb624abe32e8337718e49b0d35d57972ace016c7267f3b937c0a6b7327757643' WHERE DoktorID = 12;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$BmeKdZwhiLictrcQ$9590630be8f8a4d24e5b91106bb41fdb27cc2c9e72e558337750d2f6efe9711a081f38c523ddaffeea30d97df442ec8832cc2f6129035b17492710896c3ddee7' WHERE DoktorID = 13;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$EQhL9s5nRyK2sH6E$4f581a5f1efde4efb20ccd2bc5d8cad46fcbe4dfec026cc85c96689bc7c5fa5eba610dd5fa9467e546a5ab28e8b9d8bf82cebdd955d2eda3117d7915856458c3' WHERE DoktorID = 14;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$E6HczPMe54cAmgPz$37c61009c6829d27eaef9625733701f1f80a75a9af42339dc3205cc08f4592fe3bbbb652f0864442b377bcafba53c31403adb115ccde1e8c87fec8ace16e6501' WHERE DoktorID = 15;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$gVX8y2kZIXg17mzS$cdef271ff4496f76ef14aea5c7d64f5125bd896aa401232958f49d49992f5289bb041d01996ce23204407e3a493cd0107a90053ae3a4fd0eb790bfcbd322b5e9' WHERE DoktorID = 16;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$xRHPFh1hThYtfmYc$4e569227b101d2545e40c0183bdaa708236475201b5a04687bc134f17f4dd1e36e3b8bab50924d3b41fe2d369897eba5edc5f4d4d13311e63785014745f20ef8' WHERE DoktorID = 17;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$8VCWQ8IA5SSbFFKt$5127a5b2700eff4f544c7433268a7fe759571ccbd0d8549b03819622786b74f9e508b9a402f42c7664d62288490199b10d7377fd49eb69d2c44b4045f166d285' WHERE DoktorID = 18;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$mnOgEMq4Xv9feW5W$046dfe919fbc7b0cfec6c5cb4d02f7826fc111b7e63689f303c081162231530ea700c828fe9792db8c8037fa16c7fe3443f954dafb83489efeed5b6a409d113b' WHERE DoktorID = 19;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$Nkj1lHF7Q4nAdW1g$782d2db2c4aab46724b21a88af82766e186588b85758154ee74a244fce2200419fe5902b1e2291311beac57d023b88678e8594f20b137c1ac09b00bdee039967' WHERE DoktorID = 20;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$IPAnVH7WmoW4VKXl$be21d78fb8709faa49b12a1849b0d7528496a045e38950aea38e9128d418b8c3ff78e9e1e64ca51673e2153d866f58b176864a63a7417c11492e4d70f1fe596a' WHERE DoktorID = 21;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$xMVN3WY391Z5oG77$088d3b10aa4c0a0e279cd23e84ba14246683cce58a06a0f0e92c51cd843a7db8ebc0cc35236a717e35d3474ac793fcb72ee566b422fd68b67588d1ac99c7dacf' WHERE DoktorID = 22;
UPDATE dbo.Doktor SET ParolaHash = N'scrypt:32768:8:1$a1D9uJgaMsDgbXZf$d9327c4a830c286880cf298a45a25cd642c6d3afcb7f0141645308d82a5505b64e3ad8294132fdf0adca9985b011b5ba62663265dad196db460d4f419d9539ef' WHERE DoktorID = 23;
GO
SELECT DoktorID, Ad, Soyad, CASE WHEN ParolaHash IS NULL THEN N'yok' ELSE N'var' END AS Parola FROM dbo.Doktor ORDER BY DoktorID;
GO
