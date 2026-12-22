"""Tarayıcı testleri için gerçek uygulama + sahte Gemini. Yayında kullanılmaz.

/test/gemini adresine ne gönderilirse sonraki tanıma onu döndürür.
"""

import os
import tempfile

os.environ["DATABASE_URL"] = os.environ.get("E2E_DATABASE_URL", "postgresql:///gardirop_e2e")
os.environ["FOTOGRAF_KLASORU"] = tempfile.mkdtemp()

import uvicorn
from pydantic import BaseModel

from app.gemini import YOGUN, TanimaHatasi, taniyici
from app.kiyafet import Ozellikler
from app.main import app


class Ayar(BaseModel):
    parcalar: list[Ozellikler] = []
    yogun: bool = False


durum = Ayar()


@app.post("/api/test/gemini")
def ayarla(yeni: Ayar) -> None:
    global durum
    durum = yeni


def sahte(_: bytes) -> list[Ozellikler]:
    if durum.yogun:
        raise TanimaHatasi(YOGUN, "HTTP 503: sahte")
    return durum.parcalar


app.dependency_overrides[taniyici] = lambda: sahte

if __name__ == "__main__":
    uvicorn.run(app, port=8010, log_level="warning")
