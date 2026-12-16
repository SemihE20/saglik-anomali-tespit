USE [$(VTYS_DB_NAME)];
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
