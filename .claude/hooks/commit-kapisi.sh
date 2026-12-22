#!/bin/bash
# git commit'ten önce çalışır. Kontrol geçmezse commit durur, Claude hatayı görüp düzeltir.
cd "$CLAUDE_PROJECT_DIR" || exit 2
if git status --porcelain -uall | cut -c4- | grep -E '(^|/)\.env($|\.)|\.(pem|p8|jks|keystore)$|service-account|firebase-adminsdk' | grep -vE '\.env\.example$' >&2; then
  echo "Gizli dosya commit'e girebilir. .gitignore'a ekleyip tekrar dene." >&2; exit 2
fi
LOG=$(mktemp)
if bash scripts/kontrol.sh > "$LOG" 2>&1 < /dev/null; then rm -f "$LOG"; exit 0; fi
echo "scripts/kontrol.sh geçmedi, commit durduruldu:" >&2
tail -n 80 "$LOG" | tail -c 6000 >&2; rm -f "$LOG"
echo "Kontrolü atlatma ya da testi gevşetme; nedeni düzelt. Düzeltemiyorsan neyin engellediğini söyle." >&2
exit 2
