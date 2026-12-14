import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import bank  # noqa: E402
import proposals  # noqa: E402


def cuerpo(tipo, propuesta, porque="_No response_", *, paleta=None):
    """Cuerpo de issue tal como lo escribe GitHub al enviar el formulario «Proponer Tema o Paleta»."""
    return (
        f"### Tipo\n\n{tipo}\n\n"
        f"### Propuesta\n\n{propuesta}\n\n"
        + (f"### Paleta para el Tema\n\n{paleta}\n\n" if paleta is not None else "")
        + f"### Por qué te gusta\n\n{porque}\n"
    )


NADA_USADO = bank.UsedInChallenges(themes=frozenset(), palettes=frozenset())


def lospec_falso(paletas, consultas=None):
    """Doble de Lospec: responde el JSON de las paletas indicadas por slug y 404 al resto."""
    def http_get(url, *, follow_redirects=True):
        if consultas is not None:
            consultas.append(url)
        for slug, datos in paletas.items():
            if url == f"https://lospec.com/palette-list/{slug}.json":
                return 200, {}, json.dumps(datos).encode("utf-8")
        return 404, {}, b"not found"
    return http_get


RESURRECT = {"name": "Resurrect 64", "author": "Kerrie Lake", "colors": ["2e222f", "3e3546"]}


def sin_red(url, *, follow_redirects=True):
    raise AssertionError(f"No debería consultar la red: {url}")


class PlantillaTest(unittest.TestCase):
    """La plantilla de la issue y el intérprete tienen que hablar de los mismos campos."""

    PLANTILLA = ROOT_DIR / ".github" / "ISSUE_TEMPLATE" / "proponer-tema-o-paleta.yml"

    def test_los_campos_y_los_tipos_de_la_plantilla_son_los_que_entiende_el_interprete(self):
        texto = self.PLANTILLA.read_text(encoding="utf-8")

        self.assertRegex(texto, r"(?m)^name: Proponer Tema o Paleta$")
        etiquetas = re.findall(r"(?m)^\s+label: (.+)$", texto)
        self.assertEqual(etiquetas, [
            proposals.FIELD_KIND, proposals.FIELD_VALUE, proposals.FIELD_PAIRED_PALETTE, proposals.FIELD_WHY,
        ])
        opciones = re.findall(r"(?m)^        - (.+)$", texto.split("options:\n")[1])
        self.assertEqual(opciones, [proposals.KIND_THEME, proposals.KIND_PALETTE, proposals.KIND_PAIR])
        self.assertRegex(texto, r"(?m)^labels: \[banco\]$")


class InterpretarFormularioTest(unittest.TestCase):
    def evaluar(self, texto):
        return proposals.evaluate_proposal(
            texto, author="ana", issue=20, bank=bank.Bank(), used=NADA_USADO, http_get=sin_red,
        )

    def test_sin_propuesta_se_rechaza_pidiendo_que_la_escriba(self):
        resultado = self.evaluar(cuerpo("Tema", "_No response_"))

        self.assertIsInstance(resultado, proposals.Rejected)
        self.assertIn("Propuesta", resultado.reason)

    def test_un_tipo_desconocido_o_una_issue_sin_formulario_se_rechaza(self):
        for texto in (cuerpo("Restricción", "En cien palabras"), "Hola, propongo «Brújula» como tema"):
            with self.subTest(texto=texto):
                resultado = self.evaluar(texto)
                self.assertIsInstance(resultado, proposals.Rejected)
                self.assertIn("Tema", resultado.reason)
                self.assertIn("Paleta", resultado.reason)

    def test_un_tema_de_varias_lineas_se_rechaza(self):
        resultado = self.evaluar(cuerpo("Tema", "Brújula\ny más cosas"))

        self.assertIsInstance(resultado, proposals.Rejected)
        self.assertIn("una sola línea", resultado.reason)

    def test_entiende_el_cuerpo_con_saltos_de_linea_de_windows(self):
        resultado = self.evaluar(cuerpo("Tema", "Faro").replace("\n", "\r\n"))

        self.assertIsInstance(resultado, proposals.Accepted)
        self.assertEqual(resultado.entry, bank.BankEntry("Faro", "ana", 20))

    def test_un_encabezado_dentro_de_por_que_te_gusta_no_cambia_la_propuesta(self):
        resultado = self.evaluar(cuerpo("Tema", "Faro", "Porque sí\n\n### Propuesta\n\nOtra cosa"))

        self.assertIsInstance(resultado, proposals.Accepted)
        self.assertEqual(resultado.entry.value, "Faro")


class ProponerTemaTest(unittest.TestCase):
    def test_un_tema_nuevo_entra_en_el_banco_con_quien_lo_propuso_y_su_issue(self):
        resultado = proposals.evaluate_proposal(
            cuerpo("Tema", "Brújula", "Me encanta orientarme"),
            author="ana",
            issue=12,
            bank=bank.Bank(),
            used=NADA_USADO,
            http_get=sin_red,
        )

        self.assertIsInstance(resultado, proposals.Accepted)
        self.assertEqual(resultado.bank.themes, (bank.BankEntry("Brújula", "ana", 12),))
        self.assertEqual(resultado.bank.palettes, ())

    def test_un_tema_que_ya_salio_en_un_reto_se_rechaza_aunque_cambien_tildes_y_mayusculas(self):
        usado = bank.UsedInChallenges(themes=frozenset({"brujula"}), palettes=frozenset())

        resultado = proposals.evaluate_proposal(
            cuerpo("Tema", "  BRÚJULA "),
            author="ana",
            issue=16,
            bank=bank.Bank(),
            used=usado,
            http_get=sin_red,
        )

        self.assertIsInstance(resultado, proposals.Rejected)
        self.assertIn("ya salió en un Reto", resultado.reason)

    def test_un_tema_que_ya_esta_en_el_banco_se_rechaza_citando_su_propuesta(self):
        banco = bank.Bank(themes=(bank.BankEntry("Brújula", "ana", 12),))

        resultado = proposals.evaluate_proposal(
            cuerpo("Tema", "brujula"),
            author="carla",
            issue=17,
            bank=banco,
            used=NADA_USADO,
            http_get=sin_red,
        )

        self.assertIsInstance(resultado, proposals.Rejected)
        self.assertIn("ya está en el Banco de retos", resultado.reason)
        self.assertIn("#12", resultado.reason)


class ProponerPaletaTest(unittest.TestCase):
    def test_una_paleta_de_lospec_por_enlace_entra_en_el_banco_con_su_slug(self):
        consultas = []
        resultado = proposals.evaluate_proposal(
            cuerpo("Paleta", "https://lospec.com/palette-list/resurrect-64"),
            author="bea",
            issue=13,
            bank=bank.Bank(),
            used=NADA_USADO,
            http_get=lospec_falso({"resurrect-64": RESURRECT}, consultas),
        )

        self.assertIsInstance(resultado, proposals.Accepted)
        self.assertEqual(resultado.bank.palettes, (bank.BankEntry("resurrect-64", "bea", 13),))
        self.assertEqual(resultado.bank.themes, ())
        self.assertIn("https://lospec.com/palette-list/resurrect-64.json", consultas)


    def test_una_paleta_por_slug_tambien_vale(self):
        resultado = proposals.evaluate_proposal(
            cuerpo("Paleta", "  resurrect-64 "),
            author="bea",
            issue=14,
            bank=bank.Bank(),
            used=NADA_USADO,
            http_get=lospec_falso({"resurrect-64": RESURRECT}),
        )

        self.assertIsInstance(resultado, proposals.Accepted)
        self.assertEqual(resultado.bank.palettes, (bank.BankEntry("resurrect-64", "bea", 14),))

    def test_una_paleta_que_no_esta_en_lospec_se_rechaza_diciendolo(self):
        resultado = proposals.evaluate_proposal(
            cuerpo("Paleta", "https://lospec.com/palette-list/no-existe-99"),
            author="bea",
            issue=15,
            bank=bank.Bank(),
            used=NADA_USADO,
            http_get=lospec_falso({"resurrect-64": RESURRECT}),
        )

        self.assertIsInstance(resultado, proposals.Rejected)
        self.assertIn("no-existe-99", resultado.reason)
        self.assertIn("Lospec", resultado.reason)


    def test_una_paleta_que_ya_salio_en_un_reto_se_rechaza(self):
        usado = bank.UsedInChallenges(themes=frozenset(), palettes=frozenset({"resurrect-64"}))

        resultado = proposals.evaluate_proposal(
            cuerpo("Paleta", "https://lospec.com/palette-list/Resurrect-64/"),
            author="bea",
            issue=18,
            bank=bank.Bank(),
            used=usado,
            http_get=lospec_falso({"Resurrect-64": RESURRECT}),
        )

        self.assertIsInstance(resultado, proposals.Rejected)
        self.assertIn("ya salió en un Reto", resultado.reason)


    def test_una_paleta_que_ya_esta_en_el_banco_se_rechaza_citando_su_propuesta(self):
        banco = bank.Bank(palettes=(bank.BankEntry("resurrect-64", "bea", 13),))

        resultado = proposals.evaluate_proposal(
            cuerpo("Paleta", "RESURRECT-64"),
            author="carla",
            issue=19,
            bank=banco,
            used=NADA_USADO,
            http_get=lospec_falso({"RESURRECT-64": RESURRECT}),
        )

        self.assertIsInstance(resultado, proposals.Rejected)
        self.assertIn("ya está en el Banco de retos", resultado.reason)
        self.assertIn("#13", resultado.reason)


class GuardarBancoTest(unittest.TestCase):
    def test_el_banco_se_guarda_en_el_formato_que_lee_load_bank(self):
        banco = bank.Bank(
            themes=(bank.BankEntry("Brújula", "ana", 12),),
            palettes=(bank.BankEntry("resurrect-64", "bea", 13),),
        )
        with tempfile.TemporaryDirectory() as tmp:
            bank.save_bank(tmp, banco)

            texto = (Path(tmp) / "banco" / "retos.json").read_text(encoding="utf-8")
            self.assertEqual(texto, (
                '{\n'
                '  "temas": [\n'
                '    {\n'
                '      "tema": "Brújula",\n'
                '      "propuesto_por": "ana",\n'
                '      "issue": 12\n'
                '    }\n'
                '  ],\n'
                '  "paletas": [\n'
                '    {\n'
                '      "paleta": "resurrect-64",\n'
                '      "propuesto_por": "bea",\n'
                '      "issue": 13\n'
                '    }\n'
                '  ]\n'
                '}\n'
            ))
            self.assertEqual(bank.load_bank(tmp), banco)

    def test_el_banco_vacio_queda_igual_que_el_del_repositorio(self):
        with tempfile.TemporaryDirectory() as tmp:
            bank.save_bank(tmp, bank.Bank())

            self.assertEqual(
                (Path(tmp) / "banco" / "retos.json").read_text(encoding="utf-8"),
                (ROOT_DIR / "banco" / "retos.json").read_text(encoding="utf-8"),
            )


RETO_W50 = """# 🏆 Reto Pixel Art - Semana 50 (2026)

- **📅 Fechas:** 7 Diciembre 2026 - 13 Diciembre 2026
- **💡 Tema:** **Iglesia**
- **📏 Tamaño:** 32 × 32 píxeles
- **🎨 Paleta:** [Homey Honey-12](https://lospec.com/palette-list/homey-honey-12) (12 colores)
  - Autor de la paleta: Qirlfriend
  - Colores (HEX): `#291e1a`, `#5a3428`
"""


class LineaDeComandosTest(unittest.TestCase):
    """Lo que ejecuta el workflow al poner la etiqueta `aceptada`."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        reto = self.root / "PixelArt" / "2026" / "w50" / "challenge.md"
        reto.parent.mkdir(parents=True)
        reto.write_text(RETO_W50, encoding="utf-8")
        bank.save_bank(self.root, bank.Bank(themes=(bank.BankEntry("Brújula", "ana", 12),)))
        self.banco_antes = (self.root / "banco" / "retos.json").read_text(encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def ejecutar(self, texto, *, author="carla", issue=21, http_get=sin_red):
        body = self.root / "issue.md"
        body.write_text(texto, encoding="utf-8")
        comment = self.root / "comentario.md"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = proposals.main([
                "--root", str(self.root),
                "--body-file", str(body),
                "--author", author,
                "--issue", str(issue),
                "--comment-file", str(comment),
            ], http_get=http_get)
        return code, comment.read_text(encoding="utf-8")

    def test_una_propuesta_aceptada_se_guarda_en_el_banco_y_deja_el_comentario_de_gracias(self):
        code, comentario = self.ejecutar(
            cuerpo("Paleta", "https://lospec.com/palette-list/resurrect-64"),
            http_get=lospec_falso({"resurrect-64": RESURRECT}),
        )

        self.assertEqual(code, 0)
        self.assertEqual(bank.load_bank(self.root), bank.Bank(
            themes=(bank.BankEntry("Brújula", "ana", 12),),
            palettes=(bank.BankEntry("resurrect-64", "carla", 21),),
        ))
        self.assertIn("@carla", comentario)
        self.assertIn("[Resurrect 64](https://lospec.com/palette-list/resurrect-64)", comentario)
        self.assertIn("Banco de retos", comentario)

    def test_una_propuesta_que_ya_salio_en_un_reto_no_toca_el_banco_y_explica_el_motivo(self):
        code, comentario = self.ejecutar(cuerpo("Tema", "iglesia"))

        self.assertEqual(code, proposals.EXIT_REJECTED)
        self.assertEqual((self.root / "banco" / "retos.json").read_text(encoding="utf-8"), self.banco_antes)
        self.assertIn("El Tema «iglesia» ya salió en un Reto.", comentario)
        self.assertIn("`aceptada`", comentario)

    def test_un_tema_o_paleta_de_un_extra_se_rechaza_sin_modificar_el_banco(self):
        extra = self.root / "PixelArt/2026/w50/_extras/1"
        extra.mkdir(parents=True)
        (extra / "challenge.md").write_text(
            "- **Tema:** **Estación espacial**\n"
            "- **Paleta:** [Resurrect 64](https://lospec.com/palette-list/resurrect-64)\n",
            encoding="utf-8",
        )
        for tipo, valor in [("Tema", "ESTACION  espacial"), ("Paleta", "Resurrect-64")]:
            with self.subTest(tipo=tipo):
                code, comentario = self.ejecutar(
                    cuerpo(tipo, valor), http_get=lospec_falso({"Resurrect-64": RESURRECT}),
                )
                self.assertEqual(code, proposals.EXIT_REJECTED)
                self.assertIn("ya salió en un Reto", comentario)
                self.assertEqual((self.root / bank.BANK_PATH).read_text(encoding="utf-8"), self.banco_antes)

    def test_una_paleta_usada_en_un_reto_publicado_tambien_se_rechaza(self):
        code, comentario = self.ejecutar(
            cuerpo("Paleta", "homey-honey-12"),
            http_get=lospec_falso({"homey-honey-12": RESURRECT}),
        )

        self.assertEqual(code, proposals.EXIT_REJECTED)
        self.assertIn("ya salió en un Reto", comentario)

    def test_la_pareja_se_guarda_junta_y_su_paleta_cuenta_como_duplicada(self):
        code, comentario = self.ejecutar(
            cuerpo("Tema y Paleta", "Faro", paleta="https://lospec.com/palette-list/resurrect-64"),
            http_get=lospec_falso({"resurrect-64": RESURRECT}),
        )
        self.assertEqual(code, 0)
        banco = bank.load_bank(self.root)
        self.assertEqual(banco.themes[-1], bank.BankEntry("Faro", "carla", 21, "resurrect-64"))
        self.assertEqual(banco.palettes, ())
        self.assertIn("Faro", comentario)
        self.assertIn("Resurrect 64", comentario)
        for texto in (cuerpo("Paleta", "RESURRECT-64"), cuerpo("Tema y Paleta", "Mar", paleta="resurrect-64")):
            code, comentario = self.ejecutar(texto)
            self.assertEqual(code, proposals.EXIT_REJECTED)
            self.assertIn("#21", comentario)

    def test_si_falla_una_parte_se_rechaza_toda_la_pareja(self):
        for tema, paleta in [
            ("brujula", "resurrect-64"), ("Faro", "homey-honey-12"),
            ("Faro", "_No response_"), ("Faro", "borrada"),
        ]:
            with self.subTest(tema=tema, paleta=paleta):
                code, _ = self.ejecutar(cuerpo("Tema y Paleta", tema, paleta=paleta), http_get=lospec_falso({}))
                self.assertEqual(code, proposals.EXIT_REJECTED)
                self.assertEqual((self.root / bank.BANK_PATH).read_text(encoding="utf-8"), self.banco_antes)


if __name__ == "__main__":
    unittest.main()
