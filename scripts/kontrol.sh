#!/bin/bash
# Bütün kontroller: bash scripts/kontrol.sh   (PostgreSQL açık olmalı)
cd "$(dirname "$0")/.." || exit 1
gunluk=$(mktemp -d)
PG=/opt/homebrew/opt/postgresql@17/bin
if [ -x $PG/psql ]; then
  for ad in gardirop_test gardirop_e2e; do
    $PG/psql -lqtA | cut -d'|' -f1 | grep -qx $ad || $PG/createdb $ad || exit 1
  done
fi
backend() { cd backend && .venv/bin/ruff format --check -q . && .venv/bin/ruff check -q . && .venv/bin/mypy && .venv/bin/pytest -q; }
frontend() { cd frontend && npx tsc -b && npx oxlint --deny-warnings && npx vitest run; }
# Siteyi playwright derler; ikinci bir derleme aynı anda çalışırsa Vite ikisini çakıştırmaz, birini durdurur.
tarayici() { cd frontend && npx playwright test --reporter=line; }
gizli() {
  if git ls-files -co --exclude-standard -z | xargs -0 grep -IlE 'AIza[0-9A-Za-z_-]{35}|AQ\.[0-9A-Za-z_-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----' 2> /dev/null; then
    echo "Yukarıdaki dosyalarda gizli anahtar var."; return 1
  fi
}
isler=(gizli backend frontend tarayici)
for i in "${isler[@]}"; do ($i > "$gunluk/$i" 2>&1; echo $? > "$gunluk/$i.kod") & done
wait
sonuc=0
for i in "${isler[@]}"; do
  if [ "$(cat "$gunluk/$i.kod")" = 0 ]; then echo "✓ $i"; else echo "✗ $i"; tail -40 "$gunluk/$i"; sonuc=1; fi
done
exit $sonuc
