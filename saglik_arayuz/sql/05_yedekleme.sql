USE master;
SET NOCOUNT ON;

DECLARE @backup_dir nvarchar(4000) = N'$(VTYS_BACKUP_DIR)';
IF NULLIF(@backup_dir, N'') IS NULL THROW 50000, 'SQL Server backup directory is unavailable.', 1;

DECLARE @suffix varchar(32) = REPLACE(CONVERT(varchar(36), NEWID()), '-', '');
DECLARE @backup nvarchar(4000) = CONCAT(@backup_dir, N'\SaglikPlatformu_',
    CONVERT(char(8), SYSUTCDATETIME(), 112), N'_', @suffix, N'.bak');
BACKUP DATABASE [SaglikPlatformu] TO DISK = @backup WITH COPY_ONLY, CHECKSUM;
RESTORE VERIFYONLY FROM DISK = @backup WITH CHECKSUM;
PRINT @backup;

IF $(VTYS_RESTORE_TEST) = 1
BEGIN
    DECLARE @test_db sysname = CONCAT(N'VTYS_Restore_', @suffix);
    DECLARE @data_dir nvarchar(4000) = CONVERT(nvarchar(4000), SERVERPROPERTY('InstanceDefaultDataPath'));
    DECLARE @log_dir nvarchar(4000) = CONVERT(nvarchar(4000), SERVERPROPERTY('InstanceDefaultLogPath'));
    DECLARE @moves nvarchar(max);
    SELECT @moves = STRING_AGG(CONVERT(nvarchar(max), CONCAT(
        N'MOVE N', QUOTENAME(name, ''''), N' TO N''',
        REPLACE(CONCAT(CASE WHEN type = 1 THEN @log_dir ELSE @data_dir END, N'\', @test_db,
            N'_', file_id, CASE WHEN type = 1 THEN N'.ldf' ELSE N'.mdf' END), N'''', N''''''), N'''')), N', ')
    FROM sys.master_files WHERE database_id = DB_ID(N'SaglikPlatformu');

    IF DB_ID(@test_db) IS NOT NULL THROW 50001, 'Restore test database already exists.', 1;
    DECLARE @restore nvarchar(max) = N'RESTORE DATABASE ' + QUOTENAME(@test_db)
        + N' FROM DISK = @backup WITH CHECKSUM, ' + @moves;
    DECLARE @drop nvarchar(max) = N'DROP DATABASE ' + QUOTENAME(@test_db);
    BEGIN TRY
        EXEC sp_executesql @restore, N'@backup nvarchar(4000)', @backup;
        DECLARE @check nvarchar(max) = N'USE ' + QUOTENAME(@test_db) + N';
            DBCC CHECKDB WITH NO_INFOMSGS, ALL_ERRORMSGS;
            IF (SELECT COUNT(*) FROM sys.tables WHERE schema_id = SCHEMA_ID(N''dbo'')
                AND name IN (N''Uzmanlik'',N''Doktor'',N''Hasta'',N''HastaDoktor'',N''OlcumTuru'',N''HastaEsik'',
                    N''SaglikOlcumu'',N''Anomali'',N''AcilUyari'',N''DenetimLogu'')) <> 10
                THROW 50002, ''Expected project tables are missing.'', 1;
            SELECT COUNT(*) AS OlcumSayisi FROM dbo.SaglikOlcumu;';
        EXEC sp_executesql @check;
        EXEC sp_executesql @drop;
        PRINT N'Restore test and DBCC CHECKDB completed successfully.';
    END TRY
    BEGIN CATCH
        IF DB_ID(@test_db) IS NOT NULL EXEC sp_executesql @drop;
        THROW;
    END CATCH;
END;

