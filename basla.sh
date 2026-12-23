#!/bin/bash
# Uygulamayı kendi bilgisayarında açar: bash basla.sh   (durdurmak için Ctrl + C)
# Zaten açıksa eskisini kapatıp yeniden başlatır.
# İlk açılışta Gemini anahtarını panodan alıp macOS Anahtar Zinciri'ne kaydeder; dosyaya yazmaz.
cd "$(dirname "$0")" || exit 1
PG=/opt/homebrew/opt/postgresql@17/bin
AD=gardirop-gemini
API_PORT=${API_PORT:-8000}
SITE_PORT=${SITE_PORT:-5173}

# Yalnızca bu klasörden açılmış kopyayı kapatır; portu başka program tutuyorsa dokunmaz.
kapi_bosalt() {
  local pid klasor
  for pid in $(lsof -nP -tiTCP:"$1" -sTCP:LISTEN); do
    klasor=$(lsof -a -p "$pid" -d cwd -Fn | sed -n 's/^n//p')
    case $klasor/ in
      "$(pwd -P)"/*) kill "$pid" 2> /dev/null ;;
      *) echo "$1 numaralı portu başka bir program kullanıyor (PID $pid). Onu kapatıp yeniden dene."; exit 1 ;;
    esac
  done
  for _ in $(seq 1 20); do lsof -nP -tiTCP:"$1" -sTCP:LISTEN > /dev/null || return 0; sleep 0.25; done
  echo "Açık olan uygulama kapanmadı. Açık olduğu terminalde Ctrl + C'ye bas."; exit 1
}

$PG/pg_isready -q || brew services run postgresql@17 > /dev/null
for _ in $(seq 1 20); do $PG/pg_isready -q && break; sleep 0.5; done
$PG/pg_isready -q || { echo "PostgreSQL açılmadı."; exit 1; }
$PG/psql -lqtA | cut -d'|' -f1 | grep -qx gardirop || $PG/createdb gardirop

# Python 3.13: kıyafeti kesen onnxruntime daha yenisini desteklemiyor. Paket listesi değişince ortam yeniden kurulur.
paketler=$(cat backend/requirements*.txt)
if [ ! -x backend/.venv/bin/python3.13 ] || [ "$paketler" != "$(cat backend/.venv/kurulan.txt 2> /dev/null)" ]; then
  command -v python3.13 > /dev/null || { echo "Python 3.13 gerekli: brew install python@3.13"; exit 1; }
  echo "Python paketleri kuruluyor…"
  python3.13 -m venv --clear backend/.venv && backend/.venv/bin/pip install -q -r backend/requirements-dev.txt || exit 1
  echo "$paketler" > backend/.venv/kurulan.txt
fi
bash scripts/model_indir.sh || echo "Kesme modeli inmedi: uygulama açılır, kombin fotoğraf yerine çizimle gösterilir."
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

kapi_bosalt "$SITE_PORT"
kapi_bosalt "$API_PORT"

trap 'kill $(jobs -p) 2> /dev/null' EXIT
(cd backend && exec .venv/bin/uvicorn app.main:app --port "$API_PORT" --log-level warning --reload --reload-dir app) &
(unset GEMINI_API_KEY; cd frontend && API_ADRESI=http://127.0.0.1:$API_PORT exec npx vite --port "$SITE_PORT" --strictPort --open --logLevel warn) &
echo "Uygulama: http://localhost:$SITE_PORT"
wait
