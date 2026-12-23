"""Ekrandaki seçenekler ile sunucunun kabul ettikleri aynı olmalı."""

import re
from pathlib import Path
from typing import get_args

from app.kiyafet import Mevsim, Renk, Tarz, Tur
from app.kombin import ROL, TARZLAR, Yer


def test_frontend_listeleri_ayni():
    ts = (Path(__file__).parents[2] / "frontend/src/kiyafet.ts").read_text(encoding="utf-8")
    liste = lambda ad: re.findall(r"'([^']+)'", re.search(rf"{ad} = \[(.*?)\]", ts, re.S)[1])  # noqa: E731
    renkler = re.search(r"RENKLER.*?= \{(.*?)\n\}", ts, re.S)[1]
    assert liste("TURLER") == list(get_args(Tur))
    assert liste("MEVSIMLER") == list(get_args(Mevsim))
    assert liste("TARZLAR") == list(get_args(Tarz))
    assert [a or b for a, b in re.findall(r"(?:'([^']+)'|(\w+)): '#", renkler)] == list(get_args(Renk))
    assert liste("YERLER") == list(get_args(Yer)) == list(TARZLAR)


def test_her_turun_kombindeki_gorevi_belli():
    assert set(ROL) == set(get_args(Tur)) - {"diğer"}
