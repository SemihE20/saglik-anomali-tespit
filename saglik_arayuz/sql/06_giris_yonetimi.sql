USE [$(VTYS_DB_NAME)];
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
