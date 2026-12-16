import configparser
import os
import re
import secrets
import subprocess
import tempfile
from pathlib import Path


def kur():
    project = Path(__file__).resolve().parent
    path = project / 'ayarlar.ini'
    original = path.read_text(encoding='utf-8')
    config = configparser.ConfigParser(interpolation=None)
    config.read_string(original)
    database = config.get('veritabani', 'veritabani')
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,127}', database):
        raise SystemExit('SQL Server veritabanı adı kurulum için geçersiz.')
    server = config.get('veritabani', 'sunucu')
    port = config.getint('veritabani', 'port')
    sqlcmd = ['sqlcmd', '-S', f'tcp:{server},{port}', '-E', '-C', '-b', '-f', '65001']
    query = "SET NOCOUNT ON; SELECT DoktorID FROM dbo.Doktor ORDER BY DoktorID"
    output = subprocess.check_output(sqlcmd + ['-d', database, '-h', '-1', '-W', '-Q', query], text=True)
    doctors = [int(line) for line in output.splitlines() if line.strip()]
    if not doctors or any(config.has_section(f'doktor_sql_{doctor}') for doctor in doctors):
        raise SystemExit('Kurulum boş doktor listesi veya önceden tanımlı SQL hesapları nedeniyle durdu.')

    migration = (project / 'sql' / '07_doktor_satir_guvenligi.sql').read_text(encoding='utf-8')
    marker = 'COMMIT;\nGO\n'
    if not migration.endswith(marker):
        raise SystemExit('Satır güvenliği betiğinin işlem sonu bulunamadı.')
    statements = [migration[:-len(marker)], 'GO']
    config['veritabani']['doktor_rls'] = 'true'
    credentials = []
    for doctor in doctors:
        login = f'vtys_doktor_{doctor}_{secrets.token_hex(4)}'
        password = secrets.token_urlsafe(32) + 'Aa1!'
        credentials.append(password)
        config[f'doktor_sql_{doctor}'] = {'kullanici': login, 'sifre': password}
        statements.extend([
            f"CREATE LOGIN [{login}] WITH PASSWORD=N'{password}', CHECK_POLICY=ON, DEFAULT_DATABASE=[{database}];",
            'GO',
            f'CREATE USER [{login}] FOR LOGIN [{login}];',
            f'ALTER ROLE saglik_doktor ADD MEMBER [{login}];',
            f"INSERT guvenlik.DoktorSqlKimligi VALUES (SUSER_SID(N'{login}'),{doctor});",
            'GO',
        ])
    statements.append(marker)

    stage = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=project, prefix='.ayarlar-', delete=False)
    with stage:
        config.write(stage)
    result = subprocess.run(sqlcmd + ['-v', f'VTYS_DB_NAME={database}'],
                            input='\n'.join(statements).encode('utf-8'), capture_output=True)
    if result.returncode:
        Path(stage.name).unlink(missing_ok=True)
        details = (result.stdout + result.stderr).decode('utf-8', errors='replace')
        for password in credentials:
            details = details.replace(password, '[gizli]')
        raise SystemExit(details)
    try:
        os.replace(stage.name, path)
    except OSError as error:
        raise SystemExit(f'SQL kurulumu tamamlandı. Yapılandırmayı {stage.name} dosyasından geri alın.') from error
    print(f'{len(doctors)} doktor için ayrı SQL bağlantısı oluşturuldu.')


if __name__ == '__main__':
    kur()
