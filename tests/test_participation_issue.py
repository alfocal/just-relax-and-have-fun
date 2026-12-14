import io
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import participation_issue  # noqa: E402

# Martes de la semana 50 de 2026 (7-13 de diciembre), a mediodía en España
TUESDAY_W50 = datetime(2026, 12, 8, 11, 0, tzinfo=timezone.utc)

ASSET = "https://github.com/user-attachments/assets/"


def png(width=32, height=32):
    """PNG mínimo con su cabecera IHDR, suficiente para que la galería lea su tamaño."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"")) + chunk(b"IEND", b"")


def gif(frames=2):
    """GIF mínimo con varios fotogramas (los suficientes para que la galería lo vea animado)."""
    data = b"GIF89a" + struct.pack("<HHBBB", 32, 32, 0, 0, 0)
    for _ in range(frames):
        data += b"\x2c" + struct.pack("<HHHHB", 0, 0, 32, 32, 0) + b"\x02\x02\x44\x01\x00"
    return data + b"\x3b"


def issue_body(*, week="2026/w50", extra=None, folder="alfocal", name="Gato", image="", timelapse="", source=""):
    """Cuerpo de una issue tal como lo escribe GitHub a partir del formulario de participación."""
    def value(text):
        return text or "_No response_"
    extra_field = "" if extra is None else f"### Reto extra\n\n{value(extra)}\n\n"
    return (
        f"### Semana\n\n{value(week)}\n\n"
        f"{extra_field}### Carpeta\n\n{value(folder)}\n\n"
        f"### Nombre de la Obra\n\n{value(name)}\n\n"
        f"### Imagen\n\n{value(image)}\n\n"
        f"### Timelapse\n\n{value(timelapse)}\n\n"
        f"### Archivo fuente (.zip)\n\n{value(source)}\n"
    )


def zip_of(members):
    """Un .zip en memoria con los archivos dados ({nombre: bytes})."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


class FakeDownloader:
    """Descargador falso: sirve los adjuntos que se le dan y anota lo que se le pide."""

    def __init__(self, files):
        self.files = files
        self.requested = []

    def __call__(self, url):
        self.requested.append(url)
        if url not in self.files:
            raise OSError(f"404 {url}")
        return self.files[url]


class Repo:
    """Repositorio temporal con el constructor de la galería y la semana 50 de 2026."""

    def __init__(self, root: Path):
        self.root = root
        (root / "scripts").mkdir()
        # El constructor importa otros módulos de scripts/ (el feed...): van todos
        for script in (ROOT_DIR / "scripts").glob("*.py"):
            shutil.copy(script, root / "scripts" / script.name)
        self.add_week(2026, 50)

    def add_week(self, year, week):
        week_dir = self.root / "PixelArt" / str(year) / f"w{week:02d}"
        week_dir.mkdir(parents=True)
        (week_dir / "challenge.md").write_text(
            f"# 🏆 Reto Pixel Art - Semana {week} ({year})\n\n- **💡 Tema:** **Gato**\n", encoding="utf-8")

    def gallery(self) -> dict:
        """Ejecuta el constructor de la galería como en CI y devuelve su data.json."""
        subprocess.run([sys.executable, str(self.root / "scripts" / "build_gallery.py"), "--strict"],
                       cwd=self.root, capture_output=True, check=True)
        return json.loads((self.root / "docs" / "data.json").read_text(encoding="utf-8"))


class ParticipationIssueTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Repo(Path(self._tmp.name))
        self.now = TUESDAY_W50

    def tearDown(self):
        self._tmp.cleanup()

    def process(self, body, files=None, *, association="COLLABORATOR", login="alfocal"):
        self.download = FakeDownloader(files or {})
        return participation_issue.process_issue(
            body, association=association, login=login, download=self.download,
            root=self.repo.root, now=self.now)

    def test_coloca_la_imagen_de_un_colaborador_con_el_nombre_de_la_obra(self):
        image = png()
        result = self.process(
            issue_body(image=f'<img width="256" alt="gato" src="{ASSET}aaa" />'),
            {f"{ASSET}aaa": image})

        self.assertEqual(result.status, participation_issue.PUBLISHED)
        self.assertEqual(result.files, ["PixelArt/2026/w50/alfocal/Gato.png"])
        self.assertEqual((self.repo.root / "PixelArt/2026/w50/alfocal/Gato.png").read_bytes(), image)
        self.assertIn("https://alfocal.github.io/just-relax-and-have-fun/#/2026/w50", result.message)

    def test_participa_directamente_en_el_extra_y_reutiliza_el_nombre_en_el_principal(self):
        extra_dir = self.repo.root / "PixelArt/2026/w50/_extras/1"
        extra_dir.mkdir(parents=True)
        (extra_dir / "challenge.md").write_text(
            "# Reto extra 1\n- Tema: Nube\n- Fechas: 7 al 13 de diciembre\n- Solicitado por @ana\n"
            "- Paleta: [Cielo](https://lospec.com/palette-list/cielo)\n  - Colores: `#123456`\n",
            encoding="utf-8",
        )
        image = f"{ASSET}img"
        result = self.process(
            issue_body(extra="1", image=f"{image} {ASSET}anim", timelapse=f"{ASSET}tl", source=f"{ASSET}zip"),
            {image: png(), f"{ASSET}anim": gif(), f"{ASSET}tl": gif(),
             f"{ASSET}zip": zip_of({"Gato.aseprite": b"fuente"})})
        self.assertEqual(result.status, participation_issue.PUBLISHED, result.message)
        self.assertIn("#/2026/w50/extra-1", result.message)
        self.assertIn("PixelArt/2026/w50/_extras/1/alfocal/Gato.png", result.files)

        # Una issue antigua sin el campo de extra sigue apuntando al principal.
        original = self.process(issue_body(image=image), {image: png(64, 64)})
        self.assertEqual(original.files, ["PixelArt/2026/w50/alfocal/Gato.png"])
        # La variante añadida por Pull Request debe quedar con la Obra del extra.
        (extra_dir / "alfocal/Gato_8x.png").write_bytes(png(256, 256))
        principal, extra = self.repo.gallery()["challenges"]
        [first] = principal["submissions"][0]["artworks"]
        [second] = extra["submissions"][0]["artworks"]
        self.assertEqual(first["image"]["path"], "PixelArt/2026/w50/alfocal/Gato.png")
        self.assertIsNone(first["animation"])
        self.assertIsNone(first["timelapse"])
        self.assertEqual(first["sources"], [])
        self.assertEqual(first["variants"], [])
        base = "PixelArt/2026/w50/_extras/1/alfocal/Gato"
        self.assertEqual(second["image"]["path"], base + "_8x.png")
        self.assertEqual(second["animation"]["path"], base + ".gif")
        self.assertEqual(second["timelapse"]["path"], base + "-timelapse.gif")
        self.assertEqual([s["path"] for s in second["sources"]], [base + ".aseprite"])
        self.assertEqual([v["path"] for v in second["variants"]], [base + ".png"])

    def test_el_timelapse_y_el_fuente_del_zip_quedan_con_la_obra_en_la_galeria(self):
        source = b"aseprite"
        result = self.process(
            issue_body(
                name="Mi gato",
                image=f"![gato]({ASSET}img)",
                timelapse=f"![proceso]({ASSET}tl)",
                source="[gato.zip](https://github.com/user-attachments/files/123/gato.zip)"),
            {
                f"{ASSET}img": png(),
                f"{ASSET}tl": gif(),
                "https://github.com/user-attachments/files/123/gato.zip": zip_of({
                    "gato/dibujo.aseprite": source,
                    "__MACOSX/gato/._dibujo.aseprite": b"basura",
                    ".DS_Store": b"basura",
                }),
            })

        self.assertEqual(result.status, participation_issue.PUBLISHED, result.message)
        self.assertEqual(sorted(result.files), [
            "PixelArt/2026/w50/alfocal/Mi gato-timelapse.gif",
            "PixelArt/2026/w50/alfocal/Mi gato.aseprite",
            "PixelArt/2026/w50/alfocal/Mi gato.png",
        ])
        self.assertEqual((self.repo.root / "PixelArt/2026/w50/alfocal/Mi gato.aseprite").read_bytes(), source)
        [artwork] = self.repo.gallery()["challenges"][0]["submissions"][0]["artworks"]
        self.assertEqual(artwork["name"], "Mi gato")
        self.assertEqual(artwork["timelapse"]["filename"], "Mi gato-timelapse.gif")
        self.assertEqual([s["filename"] for s in artwork["sources"]], ["Mi gato.aseprite"])

    def test_rechaza_a_quien_no_es_colaborador_sin_tocar_el_repositorio(self):
        for association in ("CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "NONE"):
            with self.subTest(association=association):
                result = self.process(
                    issue_body(image=f"![gato]({ASSET}aaa)"), {f"{ASSET}aaa": png()},
                    association=association, login="desconocido")

                self.assertEqual(result.status, participation_issue.REJECTED)
                self.assertEqual(result.files, [])
                self.assertEqual(self.download.requested, [])
                self.assertFalse((self.repo.root / "PixelArt/2026/w50/alfocal").exists())
                self.assertIn("Pull Request", result.message)
                self.assertIn("acceso", result.message)

    def test_acepta_al_dueno_y_a_los_miembros(self):
        for association in ("OWNER", "MEMBER"):
            with self.subTest(association=association):
                result = self.process(
                    issue_body(name=f"Gato {association}", image=f"![gato]({ASSET}aaa)"),
                    {f"{ASSET}aaa": png()}, association=association)
                self.assertEqual(result.status, participation_issue.PUBLISHED, result.message)

    def test_si_la_galeria_no_entiende_la_carpeta_explica_el_problema_y_no_deja_nada(self):
        # Con una sola Obra, bar.aseprite iba con foo.png; con dos, ya no se sabe de cuál es
        folder = self.repo.root / "PixelArt/2026/w50/alfocal"
        folder.mkdir()
        (folder / "foo.png").write_bytes(png())
        (folder / "bar.aseprite").write_bytes(b"aseprite")

        result = self.process(issue_body(image=f"![gato]({ASSET}aaa)"), {f"{ASSET}aaa": png()})

        self.assertEqual(result.status, participation_issue.NEEDS_FIX)
        self.assertEqual(result.files, [])
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["bar.aseprite", "foo.png"])
        self.assertIn("PixelArt/2026/w50/alfocal/bar.aseprite", result.message)
        self.assertIn("No hay ninguna imagen con el mismo nombre", result.message)
        self.assertIn("edita", result.message.lower())

    def test_explica_lo_que_falla_en_el_formulario_sin_colocar_nada(self):
        image = f"![gato]({ASSET}img)"
        zip_url = "https://github.com/user-attachments/files/9/fuente.zip"
        files = {
            f"{ASSET}img": png(),
            f"{ASSET}img2": png(64, 64),
            f"{ASSET}pdf": b"%PDF-1.7",
            zip_url: zip_of({"a.aseprite": b"1", "b.aseprite": b"2"}),
        }
        cases = {
            "semana ilegible": (issue_body(week="la que viene", image=image), "semana"),
            "semana sin Reto": (issue_body(week="2026/w52", image=image), "ningún Reto"),
            "extra sin publicar": (issue_body(extra="1", image=image), "Reto extra 1"),
            "extra fuera del cupo": (issue_body(extra="4", image=image), "Reto extra"),
            "extra con ruta": (issue_body(extra="../otro", image=image), "Reto extra"),
            "carpeta reservada": (issue_body(folder="@_Extras", image=image), "reservada"),
            "carpeta con ruta": (issue_body(folder="../otro", image=image), "carpeta"),
            "sin nombre": (issue_body(name="", image=image), "nombre"),
            "nombre de timelapse": (issue_body(name="gato timelapse", image=image), "timelapse"),
            "sin imagen": (issue_body(image="aquí va mi gato"), "imagen"),
            "imagen que no es imagen": (issue_body(image=f"[doc.pdf]({ASSET}pdf)"), "imagen"),
            "dos imágenes del mismo tipo": (issue_body(image=f"{image}\n![otra]({ASSET}img2)"), "imagen"),
            "timelapse que no es imagen": (issue_body(image=image, timelapse=f"[doc.pdf]({ASSET}pdf)"), "Timelapse"),
            "zip con dos fuentes": (issue_body(image=image, source=f"[fuente.zip]({zip_url})"), ".zip"),
            "zip que no es zip": (issue_body(image=image, source=f"[fuente.zip]({ASSET}pdf)"), ".zip"),
            "adjunto que no se descarga": (issue_body(image=f"![gato]({ASSET}borrado)"), "descargar"),
            "obra que ya existe": (issue_body(image=image), "Ya hay"),
        }
        for case, (body, expected) in cases.items():
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                self.repo = Repo(Path(tmp))
                existing = self.repo.root / "PixelArt/2026/w50/alfocal/Gato.gif"
                if case == "obra que ya existe":
                    existing.parent.mkdir(parents=True)
                    existing.write_bytes(gif())
                result = self.process(body, files)

                self.assertEqual(result.status, participation_issue.NEEDS_FIX)
                self.assertEqual(result.files, [])
                self.assertIn(expected, result.message)
                self.assertIn("edita", result.message.lower())
                placed = [p for p in (self.repo.root / "PixelArt").rglob("*") if p.is_file()
                          and p.name != "challenge.md" and p != existing]
                self.assertEqual(placed, [])

    def test_limpia_el_nombre_de_la_obra_para_usarlo_como_nombre_de_archivo(self):
        result = self.process(
            issue_body(name='  Gato:   "el negro"/2 ', folder="@MiCarpeta", image=f"![gato]({ASSET}aaa)"),
            {f"{ASSET}aaa": png()})

        self.assertEqual(result.status, participation_issue.PUBLISHED, result.message)
        self.assertEqual(result.files, ["PixelArt/2026/w50/MiCarpeta/Gato el negro 2.png"])

    def test_si_el_constructor_de_la_galeria_se_rompe_no_da_la_obra_por_buena(self):
        (self.repo.root / "scripts" / "build_gallery.py").write_text("raise SystemExit('roto')\n", encoding="utf-8")

        with self.assertRaises(RuntimeError):
            self.process(issue_body(image=f"![gato]({ASSET}aaa)"), {f"{ASSET}aaa": png()})
        self.assertFalse((self.repo.root / "PixelArt/2026/w50/alfocal").exists())

    def test_sin_semana_ni_carpeta_usa_la_semana_actual_en_espana_y_el_usuario_en_minusculas(self):
        self.repo.add_week(2026, 51)
        # Domingo 13 de diciembre a las 23:30 UTC: en España ya es lunes de la semana 51
        self.now = datetime(2026, 12, 13, 23, 30, tzinfo=timezone.utc)
        result = self.process(
            issue_body(week="", folder="", image=f"![gato]({ASSET}aaa)"),
            {f"{ASSET}aaa": png()}, login="SGarcia")

        self.assertEqual(result.status, participation_issue.PUBLISHED)
        self.assertEqual(result.files, ["PixelArt/2026/w51/sgarcia/Gato.png"])

    def test_entiende_la_semana_escrita_de_varias_formas(self):
        self.repo.add_week(2026, 5)
        for number, week in enumerate(("2026/w05", "2026-W5", "w5", "5", "Semana 5")):
            with self.subTest(week=week):
                result = self.process(
                    issue_body(week=week, name=f"Gato {number}", image=f"![gato]({ASSET}aaa)"),
                    {f"{ASSET}aaa": png()})
                self.assertEqual(result.status, participation_issue.PUBLISHED, result.message)
                self.assertTrue(result.files[0].startswith("PixelArt/2026/w05/alfocal/"))


class IssueFormTests(unittest.TestCase):
    """El formulario de issue, el script y la hoja de participación tienen que hablar de los mismos campos."""

    def test_el_formulario_tiene_los_campos_que_lee_el_script(self):
        template = (ROOT_DIR / ".github/ISSUE_TEMPLATE/participar.yml").read_text(encoding="utf-8")
        labels = re.findall(r"^\s+label: (.+)$", template, re.MULTILINE)
        self.assertEqual(labels, participation_issue.FIELDS)

    def test_la_hoja_de_participacion_rellena_la_semana_el_extra_y_la_carpeta_del_formulario(self):
        template = (ROOT_DIR / ".github/ISSUE_TEMPLATE/participar.yml").read_text(encoding="utf-8")
        app = (ROOT_DIR / "docs/app.js").read_text(encoding="utf-8")
        self.assertIn("id: semana", template)
        self.assertIn("id: extra", template)
        self.assertIn("id: carpeta", template)
        self.assertIn("'participar.yml'", app)
        self.assertRegex(app, r"\bsemana: ")
        self.assertIn("'extra'", app)
        self.assertIn("'carpeta'", app)


if __name__ == "__main__":
    unittest.main()
