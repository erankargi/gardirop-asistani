"""Bir parçanın alabileceği değerler. Hem Gemini'ye hem gelen isteklere aynı liste uygulanır."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

Tur = Literal[
    "tişört", "polo", "gömlek", "uzun kollu", "sweatshirt", "ceket", "yelek", "mont",
    "pantolon", "eşofman", "şort", "etek", "elbise", "ayakkabı", "şapka", "diğer",
]  # fmt: skip
Renk = Literal[
    "siyah", "beyaz", "krem", "gri", "lacivert", "mavi", "açık mavi", "turkuaz", "yeşil",
    "sarı", "turuncu", "kırmızı", "pembe", "lila", "mor", "kahverengi", "bej",
]  # fmt: skip
Mevsim = Literal["yaz", "bahar", "kış"]
Tarz = Literal["günlük", "spor", "iş", "şık"]


def _tekrarsiz[T](degerler: list[T]) -> list[T]:
    return list(dict.fromkeys(degerler))


class Ozellikler(BaseModel):
    tur: Tur
    renkler: Annotated[list[Renk], Field(min_length=1, max_length=2), AfterValidator(_tekrarsiz)]
    mevsimler: Annotated[list[Mevsim], Field(min_length=1, max_length=3), AfterValidator(_tekrarsiz)]
    tarzlar: Annotated[list[Tarz], Field(min_length=1, max_length=4), AfterValidator(_tekrarsiz)]

    def ayni(self, diger: "Ozellikler") -> bool:
        """Sıra önemli değil: siyah+sarı ile sarı+siyah aynı."""
        return self.tur == diger.tur and all(
            set(getattr(self, a)) == set(getattr(diger, a)) for a in ("renkler", "mevsimler", "tarzlar")
        )
