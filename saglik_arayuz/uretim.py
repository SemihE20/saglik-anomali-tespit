import os

from waitress import serve

import app as web
from db import Veritabani, ayar


def baslat():
    web.DB = Veritabani()
    host = os.environ.get('VTYS_DOMAIN') or ayar('uretim_alani', bolum='arayuz')
    if not host:
        raise SystemExit('ayarlar.ini [arayuz] bölümünde uretim_alani tanımlanmalıdır.')
    web.app.config.update(
        SESSION_COOKIE_NAME='__Host-saglik_platformu',
        SESSION_COOKIE_SECURE=True,
        TRUSTED_HOSTS=[host],
    )

    print(f'Veri tabanı: SQL Server / {web.DB.ad}', flush=True)
    serve(web.app, host='127.0.0.1', port=8080, threads=1,
          trusted_proxy='127.0.0.1', trusted_proxy_headers={'x-forwarded-proto', 'x-forwarded-for'},
          clear_untrusted_proxy_headers=True, expose_tracebacks=False)


if __name__ == '__main__':
    baslat()
