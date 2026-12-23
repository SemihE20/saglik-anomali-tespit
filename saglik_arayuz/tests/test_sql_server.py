import hashlib
import os
from pathlib import Path
import subprocess
import secrets
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from werkzeug.security import generate_password_hash

import db
import test_app_security
import veri


@unittest.skipUnless(os.environ.get('VTYS_TEST_SQL_SERVER'), 'VTYS_TEST_SQL_SERVER is unset')
class SQLServerIntegrationTests(test_app_security.ApplicationSecurityTests, unittest.TestCase):
    @classmethod
    def sqlcmd(cls, *args, **kwargs):
        subprocess.run(['sqlcmd', '-S', os.environ['VTYS_TEST_SQL_SERVER'], '-E', '-C', '-b', *args],
                       check=True, stdout=subprocess.DEVNULL, **kwargs)

    @classmethod
    def setUpClass(cls):
        cls.database = 'VTYS_Test_' + uuid4().hex
        cls.sqlcmd('-Q', f'CREATE DATABASE [{cls.database}]')
        cls.addClassCleanup(cls.sqlcmd, '-Q', f'DROP DATABASE [{cls.database}]')
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary) / 'fixture.sql'
            statements = list(veri.DDL_MSSQL) + veri.insert_ifadeleri(veri.uret())
            fixture.write_text('\nGO\n'.join(statements) + '\nGO\n', encoding='utf-8-sig')
            cls.sqlcmd('-d', cls.database, '-f', '65001', '-i', str(fixture))
        cls.sqlcmd('-i', str(Path(__file__).resolve().parents[1] / 'sql' / '04_uygulama_yetkileri.sql'),
                   '-v', f'VTYS_DB_NAME={cls.database}')
        cls.sqlcmd('-i', str(Path(__file__).resolve().parents[1] / 'sql' / '06_giris_yonetimi.sql'),
                   '-v', f'VTYS_DB_NAME={cls.database}')
        cls.password_change_token = secrets.token_hex(32)
        digest = hashlib.sha256(cls.password_change_token.encode('ascii')).hexdigest()
        cls.password_hash = generate_password_hash('test-parola-12!')
        cls.sqlcmd('-d', cls.database, '-Q', f"INSERT dbo.ParolaYazmaYetkisi VALUES (1, 0x{digest}); "
                   f"UPDATE dbo.Doktor SET ParolaHash=N'{cls.password_hash}' WHERE DoktorID=10")

    def setUp(self):
        self.sqlcmd('-d', self.database, '-Q', 'DELETE FROM dbo.GirisDenemesi')
        settings = dict(db.AYAR['veritabani'])
        settings.update(mod='mssql', veritabani=self.database, parola_yazma_anahtari=self.password_change_token, doktor_rls='false')
        configured = patch.dict(db.AYAR['veritabani'], settings)
        configured.start()
        self.addCleanup(configured.stop)
        self.db = db.Veritabani()
        self.bind_test_app()

    def test_application_account_cannot_change_schema_or_password_hash(self):
        self.assertEqual(self.db.val('SELECT ORIGINAL_LOGIN()'), 'saglik_app')
        for statement in (
            'ALTER TABLE dbo.Doktor ADD TestSutun int NULL',
            'UPDATE dbo.Doktor SET ParolaHash = NULL WHERE DoktorID = 10',
            "EXEC dbo.DoktorParolasiDegistir 10, N'fake', N'fake', 'unauthorized'",
        ):
            with self.subTest(statement=statement):
                ok, error, _, _ = self.db.deneme([(statement, ())])
                self.assertFalse(ok)
                self.assertIn('permission', error.mesaj.lower())

    def test_login_rate_limit_is_shared_between_clients(self):
        self.client.get('/giris')
        for _ in range(8):
            response = self.client.post('/giris', data={'csrf_token': self.csrf(), 'doktor_id': '10', 'parola': 'wrong'})
            self.assertEqual(response.status_code, 200)
        self.client = test_app_security.web.app.test_client()
        self.assertEqual(self.login().status_code, 429)

    def test_password_change_invalidates_other_sessions(self):
        self.addCleanup(self.sqlcmd, '-d', self.database, '-Q',
                        f"UPDATE dbo.Doktor SET ParolaHash=N'{self.password_hash}' WHERE DoktorID=10")
        self.assertEqual(self.login().status_code, 302)
        other_session = self.client
        self.client = test_app_security.web.app.test_client()
        self.assertEqual(self.login().status_code, 302)
        new_password = 'yeni-deneme-parolasi!'
        response = self.client.post('/parola', data={
            'csrf_token': self.csrf(), 'eski_parola': self.password,
            'yeni_parola': new_password, 'parola_tekrar': new_password,
        })
        self.assertEqual(response.headers['Location'], '/giris')
        self.assertEqual(other_session.get('/').headers['Location'], '/giris')
        self.password = new_password
        self.assertEqual(self.login().status_code, 302)
