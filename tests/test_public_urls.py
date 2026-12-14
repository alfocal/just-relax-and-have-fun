import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import public_urls  # noqa: E402


class WeekUrlTests(unittest.TestCase):
    def test_enlace_de_una_semana_apunta_a_su_ruta_en_la_galeria(self):
        self.assertEqual(
            public_urls.week_url(2026, 50),
            "https://alfocal.github.io/just-relax-and-have-fun/#/2026/w50",
        )

    def test_enlace_de_un_extra_abre_su_pestana(self):
        self.assertEqual(
            public_urls.week_url(2027, 3, extra=2),
            "https://alfocal.github.io/just-relax-and-have-fun/#/2027/w03/extra-2",
        )

    def test_semana_de_un_digito_lleva_dos_digitos(self):
        self.assertEqual(
            public_urls.week_url(2027, 3),
            "https://alfocal.github.io/just-relax-and-have-fun/#/2027/w03",
        )


if __name__ == "__main__":
    unittest.main()
