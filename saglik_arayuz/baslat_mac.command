#!/bin/bash
cd "$(dirname "$0")" || exit 1
[ -f ayarlar.ini ] || cp ayarlar.ornek.ini ayarlar.ini

if ! /usr/bin/env python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" 2>/dev/null; then
  echo "Python 3.9 veya üstü bulunamadı."
  echo "python.org/downloads adresinden Python'u kurup bu dosyayı tekrar çalıştırın."
  read -r -p "Kapatmak için Enter'a basın..." _
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "İlk kurulum: sanal ortam hazırlanıyor ve paketler yükleniyor (1-2 dakika)..."
  python3 -m venv .venv || { echo "Sanal ortam oluşturulamadı."; read -r -p "Enter..." _; exit 1; }
  .venv/bin/python -m pip install -q --upgrade pip
fi

.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt || {
  echo "Paketler yüklenemedi. İnternet bağlantısını kontrol edin."
  read -r -p "Kapatmak için Enter'a basın..." _
  exit 1
}

.venv/bin/python app.py "$@"
read -r -p "Arayüz kapandı. Pencereyi kapatmak için Enter'a basın..." _
