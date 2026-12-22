"""Çalıştırma: python3 -m unittest discover deneme"""
import csv, unittest

import kombin as k

with open(k.KLASOR / "dolap.csv", encoding="utf-8") as f:
    DOLAP = list(csv.DictReader(f))
SOGUK = dict(derece=9, gok="bulutlu", yer="iş görüşmesi")
SICAK = dict(derece=30, gok="güneşli", yer="okul")


class Kombin(unittest.TestCase):
    def test_her_gun_kombin_kurulabilir(self):
        for gun in k.GUNLER:
            roller = {p["rol"] for p in k.ele(DOLAP, gun)}
            self.assertLessEqual({"üst", "alt", "ayakkabı"}, roller, gun)
            if gun["derece"] < 14:
                self.assertIn("katman", roller, gun)

    def test_eleme(self):
        nolar = lambda **g: {p["no"] for p in k.ele(DOLAP, {**SOGUK, **g})}
        self.assertNotIn("24", nolar())
        self.assertIn("07", nolar())
        self.assertNotIn("07", nolar(kirli=["07"]))
        self.assertNotIn("07", nolar(dun=["07"]))

    def test_kontrol(self):
        soguk, sicak = k.ele(DOLAP, SOGUK), k.ele(DOLAP, SICAK)
        self.assertEqual(k.kontrol(["14", "07", "11", "28"], soguk, SOGUK), [])
        self.assertTrue(k.kontrol(["14", "07", "11"], soguk, SOGUK))
        self.assertTrue(k.kontrol(["99", "07", "11", "28"], soguk, SOGUK))
        self.assertTrue(k.kontrol(["14", "19", "07", "11", "28"], soguk, SOGUK))
        self.assertTrue(k.kontrol(["03", "24", "12", "12"], sicak, SICAK))
        self.assertEqual(k.kontrol(["03", "24", "12"], sicak, SICAK), [])

    def test_hatali_cevap_bir_kez_daha_sorulur(self):
        cevaplar = [{"parcalar": ["14", "07", "11"], "neden": "x"}, {"parcalar": ["14", "07", "11", "28"], "neden": "y"}]
        gelen = []
        def sahte(a, m, girdi, sema):
            gelen.append(girdi[0]["text"])
            return cevaplar[len(gelen) - 1]
        s = k.oner("x", k.ele(DOLAP, SOGUK), SOGUK, sahte)
        self.assertEqual((s["deneme"], s["hatalar"], bool(s["ilk_hatalar"])), (2, [], True))
        self.assertIn("katman yok", gelen[1])


if __name__ == "__main__":
    unittest.main()
