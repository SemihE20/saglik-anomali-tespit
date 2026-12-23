import os
import tempfile
import unittest
from datetime import datetime

import analiz
import app as web
import veri
from db import Hata


class ApplicationSecurityTests:
    def bind_test_app(self):
        self.original_db = web.DB
        self.original_secret = web.app.secret_key
        self.original_testing = web.app.testing
        web.DB = self.db
        web.app.secret_key = 'test-secret'
        web.app.testing = True
        self.client = web.app.test_client()
        self.doctor_id = 10
        self.password = 'test-parola-12!'
        self.patient_id = self.db.val(
            'SELECT MIN(HastaID) AS n FROM HastaDoktor WHERE DoktorID = ?', self.doctor_id)
        self.other_patient_id = self.db.val(
            'SELECT MIN(h.HastaID) AS n FROM Hasta h WHERE NOT EXISTS '
            '(SELECT 1 FROM HastaDoktor x WHERE x.HastaID = h.HastaID AND x.DoktorID = ?)',
            self.doctor_id)

    def tearDown(self):
        web.DB = self.original_db
        web.app.secret_key = self.original_secret
        web.app.testing = self.original_testing

    def csrf(self):
        with self.client.session_transaction() as state:
            return state.get('_csrf_token')

    def test_secret_key_is_persistent_between_loads(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, 'flask-secret')
            first = web._load_secret_key(path)
            second = web._load_secret_key(path)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 64)

    def login(self):
        self.client.get('/giris')
        token = self.csrf()
        return self.client.post('/giris', data={
            'csrf_token': token,
            'doktor_id': str(self.doctor_id),
            'parola': self.password,
        })

    def test_guest_requires_login_and_invalid_password_is_rejected(self):
        protected_paths = [
            '/',
            '/hastalar',
            '/hasta/{}'.format(self.patient_id),
            '/olcumler',
            '/uyarilar',
            '/doktorlar',
            '/doktor/{}'.format(self.doctor_id),
            '/denetim',
            '/kisitlar',
            '/analizler',
            '/anomali-tarama',
            '/sema',
            '/sql',
        ]
        for path in protected_paths:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn('/giris', response.headers['Location'])

        self.client.get('/giris')
        response = self.client.post('/giris', data={
            'csrf_token': self.csrf(),
            'doktor_id': str(self.doctor_id),
            'parola': 'wrong-password',
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('Giriş başarısız'.encode(), response.data)

    def test_stale_login_form_is_replaced_after_secret_rotation(self):
        self.client.get('/giris')
        stale_token = self.csrf()
        web.app.secret_key = 'rotated-test-secret'

        response = self.client.post('/giris', data={
            'csrf_token': stale_token,
            'doktor_id': str(self.doctor_id),
            'parola': self.password,
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('Oturum yenilendi'.encode(), response.data)

        fresh_token = self.csrf()
        self.assertNotEqual(stale_token, fresh_token)
        response = self.client.post('/giris', data={
            'csrf_token': fresh_token,
            'doktor_id': str(self.doctor_id),
            'parola': self.password,
        })
        self.assertEqual(response.status_code, 302)

    def test_login_hash_and_assigned_patient_scope(self):
        stored = self.db.val('SELECT ParolaHash FROM Doktor WHERE DoktorID = ?', self.doctor_id)
        self.assertNotEqual(stored, self.password)
        self.assertEqual(self.login().status_code, 302)

        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.get('/hasta/{}'.format(self.patient_id)).status_code, 200)
        self.assertEqual(self.client.get('/hasta/{}'.format(self.other_patient_id)).status_code, 404)
        self.assertEqual(self.client.get('/sql').status_code, 404)

    def test_ui_does_not_render_sql_commands(self):
        self.login()
        for path in ('/', '/hastalar', '/olcumler', '/hasta/{}'.format(self.patient_id),
                     '/analizler', '/kisitlar', '/anomali-tarama', '/sema'):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(b'<pre class="sql">', response.data)
                self.assertNotIn('Çalıştırılan SQL'.encode('utf-8'), response.data)
                for command in (b'(INSERT)', b'(UPDATE)', b'(DELETE)', b'<small>INSERT</small>'):
                    self.assertNotIn(command, response.data)

        response = self.client.post('/sql', data={'csrf_token': self.csrf()})
        self.assertEqual(response.status_code, 404)

    def test_post_requires_csrf_and_unassigned_patient_cannot_be_changed(self):
        self.login()
        url = '/hasta/{}/telefon'.format(self.other_patient_id)
        response = self.client.post(url, data={'telefon': '000'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('İşlem gerçekleştirilmedi'.encode(), response.data)
        response = self.client.post(url, data={
            'csrf_token': self.csrf(),
            'telefon': '000',
        })
        self.assertEqual(response.status_code, 404)

    def test_authenticated_pages_render_with_doctor_scope(self):
        self.login()
        paths = [
            '/',
            '/hastalar',
            '/olcumler',
            '/uyarilar',
            '/doktorlar',
            '/doktor/{}'.format(self.doctor_id),
            '/denetim',
            '/kisitlar',
            '/analizler',
            '/anomali-tarama',
            '/sema',
        ]
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_transaction_rolls_back_all_steps_when_foreign_key_fails(self):
        patient_id = self.db.sonraki('Hasta', 'HastaID')
        with self.assertRaises(Hata):
            self.db.islem([
                ('INSERT INTO Hasta (HastaID, Ad, Soyad, DogumTarihi) VALUES (?, ?, ?, ?)',
                 (patient_id, 'Test', 'Hasta', '1990-01-01')),
                ('INSERT INTO HastaDoktor (HastaID, DoktorID) VALUES (?, ?)',
                 (patient_id, 999999)),
            ])
        self.assertEqual(self.db.val('SELECT COUNT(*) AS n FROM Hasta WHERE HastaID = ?', patient_id), 0)

    def test_personal_threshold_overrides_general_threshold(self):
        personal = self.db.one(
            'SELECT HastaID FROM HastaEsik WHERE OlcumTuruID = 2 AND UstEsik > 200 ORDER BY HastaID' +
            self.db.sayfa(1))
        general = self.db.one(
            'SELECT h.HastaID FROM Hasta h WHERE NOT EXISTS '
            '(SELECT 1 FROM HastaEsik e WHERE e.HastaID = h.HastaID AND e.OlcumTuruID = 2) ORDER BY h.HastaID' +
            self.db.sayfa(1))
        self.assertIsNotNone(personal)
        self.assertIsNotNone(general)

        now = datetime.now().replace(microsecond=0)
        first_measurement = self.db.sonraki('SaglikOlcumu', 'OlcumID') + 10
        first_alert = self.db.sonraki('AcilUyari', 'UyariID') + 10
        self.db.islem([
            ('INSERT INTO SaglikOlcumu (OlcumID, HastaID, OlcumTuruID, OlcumZamani, Deger) VALUES (?, ?, 2, ?, 200)',
             (first_measurement, personal['HastaID'], now)),
            (web.UYARI_URET_SQL, (first_alert, first_measurement)),
            ('INSERT INTO SaglikOlcumu (OlcumID, HastaID, OlcumTuruID, OlcumZamani, Deger) VALUES (?, ?, 2, ?, 200)',
             (first_measurement + 1, general['HastaID'], now)),
            (web.UYARI_URET_SQL, (first_alert + 1, first_measurement + 1)),
        ])
        self.assertEqual(self.db.val('SELECT COUNT(*) AS n FROM AcilUyari WHERE UyariID = ?', first_alert), 0)
        self.assertEqual(self.db.val('SELECT COUNT(*) AS n FROM AcilUyari WHERE UyariID = ?', first_alert + 1), 1)

    def test_anomaly_scan_finds_and_saves_an_outlier_for_assigned_patient(self):
        self.login()
        measurement_id = self.db.sonraki('SaglikOlcumu', 'OlcumID') + 10
        self.db.islem([(
            'INSERT INTO SaglikOlcumu (OlcumID, HastaID, OlcumTuruID, OlcumZamani, Deger) VALUES (?, ?, 1, ?, 10000)',
            (measurement_id, self.patient_id, datetime.now().replace(microsecond=0)),
        )])

        response = self.client.get('/anomali-tarama')
        self.assertEqual(response.status_code, 200)
        token = self.csrf()
        response = self.client.post('/anomali-tarama', data={'csrf_token': token}, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.db.val(
            'SELECT COUNT(*) AS n FROM Anomali WHERE OlcumID = ? AND ModelSurumu = ?',
            measurement_id, analiz.TARAMA_MODEL), 1)

    def post_form(self, url, data):
        data = dict(data)
        data['csrf_token'] = self.csrf()
        response = self.client.post(url, data=data)
        with self.client.session_transaction() as state:
            son = state.pop('son', None)
        return response, son

    def test_invalid_form_values_do_not_cause_server_errors(self):
        self.login()
        for url in ['/hasta/{}?tur=abc'.format(self.patient_id), '/olcumler?hasta=abc&tur=x&bas=2026-99-99&s=abc']:
            self.assertEqual(self.client.get(url).status_code, 200)
        cases = [
            ('/olcum-ekle', {'hasta': self.patient_id, 'tur': 1, 'deger': 'abc'}, 'sayı'),
            ('/olcum-ekle', {'hasta': self.patient_id, 'tur': 1, 'deger': 'inf'}, 'geçerli'),
            ('/olcum-ekle', {'hasta': self.patient_id, 'tur': 4, 'deger': '150'}, 'fiziksel'),
            ('/olcum-ekle', {'hasta': self.patient_id, 'tur': 1, 'deger': '80', 'zaman': '2099-01-01T10:00'}, 'gelecekte'),
            ('/hasta-ekle', {'ad': ' ', 'soyad': 'X', 'dogum': '2000-01-01'}, 'boş'),
            ('/hasta-ekle', {'ad': 'Ali', 'soyad': 'Veli', 'dogum': '1800-01-01'}, '1900'),
            ('/hasta/{}/telefon'.format(self.patient_id), {'telefon': 'abc'}, 'Telefon'),
            ('/hasta/{}/esik'.format(self.patient_id), {'tur': 'x', 'alt': '1'}, 'ölçüm türü'),
            ('/hasta/{}/esik'.format(self.patient_id), {'tur': 1, 'alt': '-5', 'ust': '90'}, '0’dan büyük'),
        ]
        for url, data, metin in cases:
            with self.subTest(url=url, data=data):
                response, son = self.post_form(url, data)
                self.assertEqual(response.status_code, 302)
                self.assertFalse(son['ok'])
                self.assertIn(metin, son['mesaj'])

    def test_redirect_target_must_be_local(self):
        self.login()
        response, son = self.post_form('/olcum-ekle', {
            'hasta': self.patient_id, 'tur': 1, 'deger': '80', 'geri': 'https://example.com/'})
        self.assertTrue(son['ok'])
        self.assertTrue(response.headers['Location'].startswith('/'))

    def test_personal_threshold_must_leave_a_valid_range(self):
        self.login()
        hasta = self.db.val('SELECT MIN(x.HastaID) AS n FROM HastaDoktor x WHERE x.DoktorID = ? AND NOT EXISTS '
                            '(SELECT 1 FROM HastaEsik e WHERE e.HastaID = x.HastaID AND e.OlcumTuruID = 1)', self.doctor_id)
        _, son = self.post_form('/hasta/{}/esik'.format(hasta), {'tur': 1, 'alt': '130', 'ust': ''})
        self.assertFalse(son['ok'])
        self.assertIn('geçerli bir aralık', son['mesaj'])
        self.assertEqual(self.db.val('SELECT COUNT(*) AS n FROM HastaEsik WHERE HastaID = ? AND OlcumTuruID = 1', hasta), 0)

    def test_alert_status_is_validated_and_unchanged_status_is_not_logged(self):
        self.login()
        uyari = self.db.one('SELECT UyariID, Durum, HastaID FROM vw_UyariDetay WHERE HastaID IN '
                            '(SELECT HastaID FROM HastaDoktor WHERE DoktorID = ?) ORDER BY UyariID', self.doctor_id)
        once = self.db.val('SELECT COUNT(*) AS n FROM DenetimLogu')
        _, son = self.post_form('/uyari/{}/durum'.format(uyari['UyariID']), {'durum': 'Bekliyor'})
        self.assertFalse(son['ok'])
        _, son = self.post_form('/uyari/{}/durum'.format(uyari['UyariID']), {'durum': uyari['Durum']})
        self.assertFalse(son['ok'])
        self.assertEqual(self.db.val('SELECT COUNT(*) AS n FROM DenetimLogu'), once)

    def test_new_patient_without_records_can_be_deleted(self):
        self.login()
        response, son = self.post_form('/hasta-ekle', {'ad': 'Deneme', 'soyad': 'Kayıt', 'dogum': '1990-01-01'})
        self.assertTrue(son['ok'])
        yeni = int(response.headers['Location'].rstrip('/').split('/')[-1])
        response, son = self.post_form('/hasta/{}/sil'.format(yeni), {})
        self.assertTrue(son['ok'])
        self.assertIsNone(self.db.one('SELECT HastaID FROM Hasta WHERE HastaID = ?', yeni))
        response, son = self.post_form('/hasta/{}/sil'.format(self.patient_id), {})
        self.assertFalse(son['ok'])
        self.assertIsNotNone(self.db.one('SELECT HastaID FROM Hasta WHERE HastaID = ?', self.patient_id))

    def test_constraint_lab_is_available_for_every_doctor(self):
        for doktor in range(10, 24):
            with web.app.test_request_context():
                from flask import session
                session['doktor_id'] = doktor
                self.assertGreaterEqual(len(web.senaryolar()), 10)

