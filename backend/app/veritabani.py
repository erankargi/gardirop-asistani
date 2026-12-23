"""Bağlantı havuzu ve tablo güncellemeleri."""

from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import Depends
from psycopg import Connection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool

from . import ayar

Baglanti = Connection[DictRow]

havuz: ConnectionPool[Baglanti] = ConnectionPool(
    ayar.VERITABANI, min_size=1, max_size=5, open=False, kwargs={"row_factory": dict_row}
)


def baglanti() -> Iterator[Baglanti]:
    """İstek boyunca tek bağlantı verir: hata çıkarsa geri alır, çıkmazsa kaydeder."""
    with havuz.connection() as b:
        yield b


# "function": kayıt, cevap gönderilmeden önce tamamlanır; sonraki istek eski veriyi görmez.
Db = Annotated[Baglanti, Depends(baglanti, scope="function")]


def tablolari_guncelle() -> None:
    """sql/ klasöründeki dosyaları sırayla ve yalnızca bir kez çalıştırır."""
    with havuz.connection() as b:
        b.execute("SELECT pg_advisory_xact_lock(7301)")
        b.execute("CREATE TABLE IF NOT EXISTS surum (dosya text PRIMARY KEY)")
        yapilan = {s["dosya"] for s in b.execute("SELECT dosya FROM surum")}
        for dosya in sorted((ayar.KOK / "sql").glob("*.sql")):
            if dosya.name not in yapilan:
                b.execute(dosya.read_bytes())
                b.execute("INSERT INTO surum VALUES (%s)", (dosya.name,))


def tek(b: Baglanti, sorgu: str, degerler: tuple[Any, ...] = ()) -> DictRow | None:
    return b.execute(sorgu.encode(), degerler).fetchone()
