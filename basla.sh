#!/bin/bash
# Uygulamayı kendi bilgisayarında açar: bash basla.sh   (durdurmak için Ctrl + C)
# İlk açılışta Gemini anahtarını panodan alıp macOS Anahtar Zinciri'ne kaydeder; dosyaya yazmaz.
cd "$(dirname "$0")" || exit 1
PG=/opt/homebrew/opt/postgresql@17/bin
AD=gardirop-gemini

$PG/pg_isready -q || brew services run postgresql@17 > /dev/null
for _ in $(seq 1 20); do $PG/pg_isready -q && break; sleep 0.5; done
$PG/pg_isready -q || { echo "PostgreSQL açılmadı."; exit 1; }
$PG/psql -lqtA | cut -d'|' -f1 | grep -qx gardirop || $PG/createdb gardirop

[ -x backend/.venv/bin/uvicorn ] || { python3 -m venv backend/.venv && backend/.venv/bin/pip install -q -r backend/requirements-dev.txt; } || exit 1
[ -d frontend/node_modules ] || (cd frontend && npm ci --no-audit --no-fund) || exit 1

pano=$(pbpaste | tr -d '[:space:]')
if [[ $pano =~ ^(AQ\.|AIza)[0-9A-Za-z_.-]{20,}$ ]]; then
  # Komut satırında görünmesin diye anahtar standart girdiden verilir.
  echo "add-generic-password -U -a gardirop -s $AD -w $pano" | security -i && pbcopy < /dev/null && echo "Anahtar kaydedildi, pano temizlendi."
fi
unset pano
GEMINI_API_KEY=$(security find-generic-password -a gardirop -s $AD -w 2> /dev/null)
export GEMINI_API_KEY
[ -n "$GEMINI_API_KEY" ] && echo "Asistan bağlı." || echo "Anahtar yok: uygulama açılır, asistan çalışmaz. Anahtarı kopyalayıp yeniden başlatabilirsin."

trap 'kill $(jobs -p) 2> /dev/null' EXIT
(cd backend && exec .venv/bin/uvicorn app.main:app --port 8000 --log-level warning) &
(unset GEMINI_API_KEY; cd frontend && exec npx vite --port 5173 --strictPort --open --logLevel warn) &
echo "Uygulama: http://localhost:5173"
wait
