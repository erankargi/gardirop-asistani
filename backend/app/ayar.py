"""Ortam değişkenlerinden okunan ayarlar. Gizli değerler koda yazılmaz."""

import os
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent

VERITABANI = os.environ.get("DATABASE_URL", "postgresql:///gardirop")
FOTOGRAF_KLASORU = Path(os.environ.get("FOTOGRAF_KLASORU", KOK / "veri" / "fotograflar"))
MODEL_KLASORU = Path(os.environ.get("MODEL_KLASORU", KOK / "veri" / "model"))
# Hava durumu bu şehir için alınır; kullanıcının konumu istenmez.
SEHIR, ENLEM, BOYLAM = "İstanbul", 41.01, 28.95
GEMINI_ANAHTARI = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODELI = os.environ.get("GEMINI_MODELI", "gemini-3.5-flash-lite")
# Yayında çerez yalnızca https üzerinden gider; yerelde http kullanıldığı için kapalı.
GUVENLI_CEREZ = os.environ.get("GUVENLI_CEREZ") == "1"
