import configparser
import os
import secrets
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from werkzeug.security import generate_password_hash

import app as web
import db
import veri


@unittest.skipUnless(os.environ.get('VTYS_TEST_SQL_SERVER'), 'VTYS_TEST_SQL_SERVER is unset')
class DoctorRlsTests(unittest.TestCase):
    def test_two_doctors_cannot_see_each_others_patients(self):
        server = os.environ['VTYS_TEST_SQL_SERVER']
        database = 'VTYS_RlsTest_' + uuid4().hex
        base = ['sqlcmd', '-S', server, '-E', '-C', '-b']
        logins = []

        def sql(*args, statement=None):
            result = subprocess.run(base + list(args), input=statement, text=True, capture_output=True)
            if result.returncode:
                message = result.stdout + result.stderr if statement is None else 'SQL setup statement failed.'
                self.fail(message)

        sql('-Q', f'CREATE DATABASE [{database}]')
        try:
            project = Path(__file__).resolve().parents[1]
            with tempfile.TemporaryDirectory() as directory:
                fixture = Path(directory) / 'fixture.sql'
                statements = list(veri.DDL_MSSQL) + veri.insert_ifadeleri(veri.uret())
                fixture.write_text('\nGO\n'.join(statements) + '\nGO\n', encoding='utf-8-sig')
                sql('-d', database, '-f', '65001', '-i', str(fixture))
            for script in ('04_uygulama_yetkileri', '06_giris_yonetimi', '07_doktor_satir_guvenligi'):
                sql('-i', str(project / 'sql' / f'{script}.sql'), '-v', f'VTYS_DB_NAME={database}')

            web_password = secrets.token_urlsafe(24)
            password_hash = generate_password_hash(web_password)
            config = configparser.ConfigParser(interpolation=None)
            fixture_settings = dict(db.AYAR['veritabani'])
            fixture_settings.update(veritabani=database, doktor_rls='true')
            config['veritabani'] = fixture_settings
            with patch.object(db, 'AYAR', config):
                for doctor_id in (10, 11):
                    login = 'vtys_test_' + uuid4().hex
                    password = secrets.token_urlsafe(24) + 'Aa1!'
                    sql(statement=f"CREATE LOGIN [{login}] WITH PASSWORD=N'{password}', CHECK_POLICY=ON;\nGO\n")
                    logins.append(login)
                    sql('-d', database, statement=f"CREATE USER [{login}] FOR LOGIN [{login}]; "
                        f"ALTER ROLE saglik_doktor ADD MEMBER [{login}]; "
                        f"INSERT guvenlik.DoktorSqlKimligi VALUES (SUSER_SID(N'{login}'),{doctor_id}); "
                        f"UPDATE dbo.Doktor SET ParolaHash=N'{password_hash}' WHERE DoktorID={doctor_id};\nGO\n")
                    db.AYAR[f'doktor_sql_{doctor_id}'] = {'kullanici': login, 'sifre': password}

                database_connection = db.Veritabani()
                self.assertEqual(database_connection.val('SELECT COUNT(*) FROM dbo.Hasta'), 0)
                patient_ids = {}
                for doctor_id, login in zip((10, 11), logins):
                    with web.app.test_request_context():
                        database_connection.doktor_bagla(doctor_id)
                        self.assertEqual(database_connection.val('SELECT ORIGINAL_LOGIN()'), login)
                        patient_ids[doctor_id] = {r['HastaID'] for r in database_connection.q('SELECT HastaID FROM dbo.Hasta')}

                with patch.object(web, 'DB', database_connection), patch.dict(web.app.config, TESTING=True):
                    for doctor_id, other_id in ((10, 11), (11, 10)):
                        own_patient = min(patient_ids[doctor_id] - patient_ids[other_id])
                        foreign_patient = min(patient_ids[other_id] - patient_ids[doctor_id])
                        with web.app.test_client() as client:
                            client.get('/giris')
                            with client.session_transaction() as session:
                                csrf = session['_csrf_token']
                            self.assertEqual(client.post('/giris', data={
                                'csrf_token': csrf, 'doktor_id': doctor_id, 'parola': web_password,
                            }).status_code, 302)
                            for url in ('/', '/hastalar', f'/hasta/{own_patient}', '/sema', '/analizler', '/kisitlar'):
                                self.assertEqual(client.get(url).status_code, 200, url)
                            self.assertEqual(client.get(f'/hasta/{foreign_patient}').status_code, 404)
                            with client.session_transaction() as session:
                                csrf = session['_csrf_token']
                            patient = client.post('/hasta-ekle', data={
                                'csrf_token': csrf, 'ad': 'Sentetik', 'soyad': 'RLS', 'dogum': '1990-01-01',
                            })
                            self.assertTrue(patient.headers['Location'].startswith('/hasta/'))
                            self.assertEqual(client.get(patient.headers['Location']).status_code, 200)
        finally:
            sql('-Q', f'DROP DATABASE [{database}]')
            for login in logins:
                sql('-Q', f'DROP LOGIN [{login}]')
