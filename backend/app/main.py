from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import alayim, benzet, dolap, eksik, fotograf, giris, gorsel, hafta, hava, kombin, unutulan
from .veritabani import havuz, tablolari_guncelle


@asynccontextmanager
async def yasam(_: FastAPI) -> AsyncIterator[None]:
    havuz.open(wait=True, timeout=10)
    tablolari_guncelle()
    yield
    havuz.close()


app = FastAPI(title="Gardırop asistanı", lifespan=yasam)
for modul in (giris, fotograf, dolap, hava, kombin, gorsel, alayim, eksik, unutulan, hafta, benzet):
    app.include_router(modul.yol)
