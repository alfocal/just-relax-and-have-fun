import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

from test_build_gallery import GalleryBuild
from test_generate_challenge import _make_http_stub
from test_participation_issue import gif, png

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import extra_issue  # noqa: E402


def solicitud(extra, semana="2026/w50"):
    return f"### Semana\n\n{semana}\n\n### Reto extra solicitado\n\n{extra}\n"


class SolicitudExtraTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.gallery = GalleryBuild(self.root)
        self.gallery.add_challenge("2026", "w50", "# Semana 50\n- Tema: Río\n- Fechas: 7 al 13 de diciembre\n")
        self.week = self.root / "PixelArt/2026/w50"

    def publicar(self, autor, extra=0, archivo="gato.png"):
        reto = self.week / "_extras" / str(extra) if extra else self.week
        (reto / autor).mkdir(exist_ok=True)
        (reto / autor / archivo).write_bytes(png() if archivo.endswith(".png") else b"")

    def procesar(self, texto, login="Ana", *, fallo_lospec=False, registro=""):
        words_file = self.root / "palabras.txt"
        words_file.write_text("río\nsol\nmar\nluna\n", encoding="utf-8")
        http_get = _make_http_stub(
            random_slugs=[] if fallo_lospec else ["azul", "noche", "cielo"],
            palettes={slug: {"name": slug.title(), "colors": ["0000ff"]} for slug in ("azul", "noche", "cielo")},
        )
        return extra_issue.process_issue(
            texto, login=login, root=self.root, http_get=http_get, rng=random.Random(0),
            words_file=words_file, record=registro,
        )

    def test_una_imagen_vacia_o_ilegible_no_acredita_una_obra(self):
        carpeta = self.week / "ana"
        carpeta.mkdir()
        for nombre, contenido in [("a.png", b""), ("a.png", png()[:24]), ("a.jpeg", b"texto"),
                                  ("a.webp", b"RIFF1234WEBP"), ("a.gif", gif()[:10])]:
            with self.subTest(nombre=nombre, longitud=len(contenido)):
                (carpeta / nombre).write_bytes(contenido)
                self.assertEqual(self.procesar(solicitud(1)).status, "rejected")
                (carpeta / nombre).unlink()
        (carpeta / "a.gif").write_bytes(gif())
        self.assertEqual(self.procesar(solicitud(1)).status, "created")

    def test_solicitud_de_una_semana_pasada_hasta_la_galeria(self):
        self.publicar("ana")
        resultado = self.procesar(solicitud(1))

        self.assertEqual(resultado.status, "created", resultado.message)
        self.assertIn("#/2026/w50/extra-1", resultado.message)
        self.assertCountEqual(resultado.files, [
            "PixelArt/2026/w50/_extras/1/challenge.md", "PixelArt/2026/w50/_extras/1/azul.pal",
        ])
        carpeta = self.week / "_extras/1"
        self.assertIn("32 × 32", (carpeta / "challenge.md").read_text(encoding="utf-8"))
        self.assertEqual((carpeta / "azul.pal").read_bytes(), b"JASC-PAL\r\n0100\r\n1\r\n0 0 255\r\n")
        principal, extra = self.gallery.run()["challenges"]
        self.assertEqual(principal["theme"], "Río")
        self.assertEqual((extra["theme"], extra["palette"]["name"]), ("Mar", "Azul"))
        self.assertEqual(extra["dates"], "7 al 13 de diciembre")
        self.assertEqual(extra["requestedBy"], "Ana")
        self.assertEqual(extra["submissions"], [])

    def test_solo_vale_una_semana_iso_publicada_y_el_siguiente_extra_del_1_al_3(self):
        self.publicar("ana")
        (self.week.parent / "w49").mkdir()
        for semana, numero in [
            ("2025/w53", 1), ("2026/w48", 1), ("2026/w49", 1), ("w50", 1), ("", 1),
            ("2026/w50", 0), ("2026/w50", 2), ("2026/w50", 4), ("2026/w50", "a"),
        ]:
            with self.subTest(semana=semana, numero=numero):
                resultado = self.procesar(solicitud(numero, semana))
                self.assertEqual(resultado.status, "rejected")
                self.assertTrue(resultado.message)
                self.assertFalse(resultado.files)
                self.assertFalse((self.week / "_extras").exists())

    def test_la_misma_cuenta_puede_pedir_los_tres_si_participa_en_cada_reto_anterior(self):
        for numero, previo in [(1, "principal"), (2, "extra 1"), (3, "extra 2")]:
            rechazo = self.procesar(solicitud(numero))
            self.assertEqual(rechazo.status, "rejected")
            self.assertIn(f"Reto {previo}", rechazo.message)
            self.assertIn("Obra", rechazo.message)
            self.publicar("ana", numero - 1)
            self.assertEqual(self.procesar(solicitud(numero)).status, "created")

        self.assertEqual(self.procesar(solicitud(4)).status, "rejected")
        self.assertEqual([c["theme"] for c in self.gallery.run()["challenges"]], ["Río", "Mar", "Luna", "Sol"])

    def test_sgarcia_acredita_solo_a_sergiga_que_puede_empezar_por_el_extra_1(self):
        self.publicar("ana")
        self.procesar(solicitud(1))
        self.publicar("sgarcia", 1)
        texto = solicitud(2) + "\n### Carpeta\n\nsgarcia\n"
        for cuenta in ("sgarcia", "ana"):
            self.assertEqual(self.procesar(texto, cuenta).status, "rejected")

        self.assertEqual(self.procesar(texto, "sergiga").status, "created")
        self.assertEqual(self.gallery.run()["challenges"][-1]["requestedBy"], "sergiga")

    def test_una_ficha_incompleta_no_ocupa_una_plaza_ni_recibe_enlace(self):
        self.publicar("ana")
        self.procesar(solicitud(1))
        ruta = self.week / "_extras/1/challenge.md"
        ficha = ruta.read_text(encoding="utf-8").splitlines()
        for campo in ("Solicitado por", "Paleta:", "Tema:", "Fechas:", "#0000ff"):
            with self.subTest(campo=campo):
                ruta.write_text("\n".join(linea for linea in ficha if campo not in linea), encoding="utf-8")
                with self.assertRaisesRegex(AssertionError, "w50/_extras/1/challenge.md"):
                    self.gallery.run()
                respuesta = self.procesar(solicitud(1))
                self.assertEqual(respuesta.status, "failed")
                self.assertNotIn("#/2026/w50/extra-1", respuesta.message)

    def test_editar_la_issue_despues_del_fallo_recupera_el_destino_inicial(self):
        self.publicar("ana")
        fallo = self.procesar(solicitud(1), fallo_lospec=True)
        self.assertIn("<!-- reto-extra:2026/w50/1 -->", fallo.record)

        primera = self.procesar(solicitud(2), registro=fallo.record)
        self.assertEqual(primera.status, "created")
        self.assertFalse(primera.record)
        self.publicar("ana", 1)

        reintento = self.procesar(solicitud(2), registro=fallo.record)
        self.assertEqual(reintento.status, "existing")
        self.assertIn("#/2026/w50/extra-1", reintento.message)
        self.assertFalse(reintento.record)
        self.assertFalse((self.week / "_extras/2").exists())

    def test_solicitud_repetida_recupera_el_enlace_y_la_atribucion_original(self):
        self.publicar("ana")
        self.procesar(solicitud(1))
        carpeta = self.week / "_extras/1"
        antes = {p.name: p.read_bytes() for p in carpeta.iterdir()}

        repetida = self.procesar(solicitud(1), "bea", fallo_lospec=True)
        self.assertEqual(repetida.status, "existing")
        self.assertIn("#/2026/w50/extra-1", repetida.message)
        self.assertEqual(repetida.files, [])
        self.assertEqual(antes, {p.name: p.read_bytes() for p in carpeta.iterdir()})
        self.assertFalse((self.week / "_extras/2").exists())

    def test_si_falla_lospec_el_mismo_numero_se_puede_reintentar(self):
        self.publicar("ana")
        resultado = self.procesar(solicitud(1), fallo_lospec=True)
        self.assertEqual(resultado.status, "failed")
        self.assertIn("Lospec", resultado.message)
        self.assertIn("reintentar", resultado.message)
        self.assertFalse((self.week / "_extras/1").exists())
        self.assertEqual(self.procesar(solicitud(1)).status, "created")

    def test_si_la_validacion_falla_no_quedan_ficha_ni_paleta_parciales(self):
        self.publicar("ana")
        self.publicar("bea", archivo="gato.aseprite")
        resultado = self.procesar(solicitud(1))
        self.assertEqual(resultado.status, "failed")
        self.assertIn("reintentar", resultado.message)
        self.assertFalse((self.week / "_extras/1").exists())
        self.publicar("bea")
        self.assertEqual(self.procesar(solicitud(1)).status, "created")

    def test_sergiga_tambien_recibe_credito_por_la_carpeta_por_defecto_de_su_cuenta(self):
        self.publicar("sergiga")
        self.assertEqual(self.procesar(solicitud(1), "Sergiga").status, "created")

    def test_el_workflow_recupera_el_resultado_de_una_solicitud_ya_publicada(self):
        self.publicar("ana")
        self.procesar(solicitud(1))
        issue = self.root / "issue.md"
        issue.write_text(solicitud(1), encoding="utf-8")
        salida = self.root / "resultado.json"
        extra_issue.main(["--body-file", str(issue), "--login", "ana",
                          "--root", str(self.root), "--result-file", str(salida)])

        resultado = json.loads(salida.read_text(encoding="utf-8"))
        self.assertEqual(resultado["status"], "existing")
        self.assertIn("#/2026/w50/extra-1", resultado["message"])
        self.assertEqual(resultado["files"], [])

    def test_otra_semana_una_carpeta_vacia_una_fuente_o_un_timelapse_no_acreditan_una_obra(self):
        self.gallery.add_challenge("2026", "w49", "# Semana 49\n- Tema: Primavera\n")
        otra = self.week.parent / "w49/ana"
        otra.mkdir()
        (otra / "gato.png").touch()
        (self.week / "ana").mkdir()
        for archivo in [None, "gato.aseprite", "gato-timelapse.gif", "gato.gif"]:
            if archivo:
                (self.week / "ana" / archivo).write_bytes(b"GIF89a")
            with self.subTest(archivo=archivo):
                resultado = self.procesar(solicitud(1))
                self.assertEqual(resultado.status, "rejected")
                self.assertIn("Reto principal", resultado.message)
                self.assertFalse((self.week / "_extras").exists())

    def test_el_formulario_de_la_galeria_genera_la_solicitud_correcta(self):
        plantilla = (ROOT / ".github/ISSUE_TEMPLATE/reto-extra.yml").read_text(encoding="utf-8")
        valores = {"semana": "2026/w50", "extra": "1"}
        texto = ""
        for linea in plantilla.splitlines():
            if linea.strip().startswith("id: "):
                valor = valores[linea.strip()[4:]]
            if linea.strip().startswith("label: "):
                texto += f"### {linea.strip()[7:]}\n\n{valor}\n\n"

        self.publicar("ana")
        resultado = self.procesar(texto)
        self.assertEqual(resultado.status, "created", resultado.message)
        self.assertIn("#/2026/w50/extra-1", resultado.message)

    def test_dos_solicitudes_de_la_ultima_plaza_y_reintento_tras_fallo_del_despliegue(self):
        for numero in (1, 2):
            self.publicar("ana", numero - 1)
            self.procesar(solicitud(numero))
        self.publicar("ana", 2)
        self.publicar("bea", 2)

        # Ambas piden el 3. Al actualizar main, Bea encuentra ya el de Ana.
        peticion = solicitud(3)
        primera = self.procesar(peticion, "ana")
        segunda = self.procesar(peticion, "bea", fallo_lospec=True)
        # Tras un despliegue fallido, la primera issue también puede recuperar el enlace.
        reintento = self.procesar(peticion, "ana", fallo_lospec=True)
        self.assertEqual(primera.status, "created")
        for respuesta in (primera, segunda, reintento):
            self.assertIn("#/2026/w50/extra-3", respuesta.message)
        for respuesta in (segunda, reintento):
            self.assertEqual(respuesta.status, "existing")
            self.assertFalse(respuesta.files)
        datos = self.gallery.run()
        self.assertEqual(datos["totalChallenges"], 4)
        self.assertEqual(datos["challenges"][-1]["requestedBy"], "ana")
        self.assertCountEqual([p.name for p in (self.week / "_extras/3").iterdir()],
                              ["challenge.md", "cielo.pal"])
