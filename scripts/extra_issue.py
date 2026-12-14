"""Solicitud de un Reto extra sobre la copia vigente de main que prepara el workflow."""

import argparse
from dataclasses import asdict, dataclass, field, replace
from datetime import date
import json
from pathlib import Path
import re
import shutil
import struct
from tempfile import TemporaryDirectory

import build_gallery
from generate_challenge import draw_extra, render_challenge_md, week_info
from participation_issue import find_week_dir, gallery_errors, parse_fields
from public_urls import week_url

FIELD_WEEK = "Semana"
FIELD_EXTRA = "Reto extra solicitado"

# Carpeta de Autor → cuenta de GitHub, ambas en minúsculas. Cada carpeta es exclusiva.
FOLDER_ACCOUNTS = {"sgarcia": "sergiga"}
RETRY = "No se ha gastado ningún extra. Edita la issue sin cambiar el número para reintentar la solicitud."


@dataclass
class Result:
    status: str
    message: str
    files: list[str] = field(default_factory=list)


def has_artwork(directory, login):
    """Cuenta solo las Obras que reconoce la galería en el Reto anterior."""
    account = login.lower()
    for path in directory.iterdir():
        folder = path.name.lower()
        if FOLDER_ACCOUNTS.get(folder, folder) == account and path.is_dir():
            try:
                if build_gallery.build_submission(path.name, path, path.name, {}):
                    return True
            except struct.error:  # Cabecera de imagen incompleta
                continue
    return False


def publish(root, target, markdown, palette):
    """Valida en una copia para que el constructor no regenere Paletas de otros Retos."""
    relative = target.relative_to(root)
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        shutil.copytree(root / "PixelArt", stage / "PixelArt")
        shutil.copytree(Path(__file__).parent, stage / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        if (root / "banco").exists():
            shutil.copytree(root / "banco", stage / "banco")
        candidate = stage / relative
        candidate.mkdir(parents=True)
        (candidate / "challenge.md").write_text(markdown, encoding="utf-8")
        filename = build_gallery.palette_download_name(palette.name)
        expected = build_gallery.palette_file_text(palette.colors).replace("\n", "\r\n").encode("ascii")
        if gallery_errors(stage) or (candidate / filename).read_bytes() != expected:
            raise RuntimeError("Falló la validación del Reto extra.")
        target.parent.mkdir(exist_ok=True)
        candidate.rename(target)
    return [(relative / name).as_posix() for name in ("challenge.md", filename)]


def process_issue(body, *, login, root, http_get=None, rng=None, words_file=None):
    """Genera y valida el Reto solicitado y devuelve la respuesta que recibirá el Autor."""
    fields = parse_fields(body)
    match = re.fullmatch(r"([0-9]{4})/w([0-9]{1,2})", fields.get(FIELD_WEEK, ""), re.IGNORECASE)
    if not match or not build_gallery.iso_week_exists(*map(int, match.groups())):
        return Result("rejected", "Escribe una semana ISO válida, por ejemplo, `2026/w50`.")
    year, week = map(int, match.groups())
    if fields.get(FIELD_EXTRA) not in ("1", "2", "3"):
        return Result("rejected", "Solo se pueden solicitar los Retos extra 1, 2 y 3 de cada semana.")
    extra = int(fields[FIELD_EXTRA])
    root = Path(root)
    week_dir = find_week_dir(root, year, week)
    if not week_dir or not (week_dir / "challenge.md").is_file():
        return Result("rejected", f"No hay Reto principal publicado en la semana {week} de {year}.")
    previous = week_dir
    for number in range(1, extra):
        previous = week_dir / "_extras" / str(number)
        if not (previous / "challenge.md").is_file():
            return Result("rejected", f"Primero hay que generar el Reto extra {number} de la semana {week} de {year}.")
    target = week_dir / "_extras" / str(extra)
    link = week_url(year, week, extra)
    if (target / "challenge.md").is_file():
        return Result("existing", f"El [Reto extra {extra}]({link}) ya está publicado. ¡Puedes participar!")
    if not has_artwork(previous, login):
        requirement = "Reto principal" if extra == 1 else f"Reto extra {extra - 1}"
        return Result("rejected", f"Para pedir el Reto extra {extra} necesitas una Obra publicada con tu cuenta "
                                  f"en el [{requirement} de la semana {week} de {year}]({week_url(year, week, extra - 1)}).")

    principal = build_gallery.parse_challenge_md(week_dir / "challenge.md")
    info = week_info(date.fromisocalendar(year, week, 1))
    info = replace(info, title=f"{info.title} — Reto extra {extra}", dates=principal["dates"] or info.dates)
    try:
        theme, palette = draw_extra(root, words_file=words_file, http_get=http_get, rng=rng)
    except (RuntimeError, ValueError, OSError):
        return Result("failed", f"No he podido sortear un Tema disponible y una Paleta válida de Lospec. {RETRY}")
    markdown = render_challenge_md(info, theme, palette, requested_by=login)

    try:
        files = publish(root, target, markdown, palette)
    except (RuntimeError, OSError):
        return Result("failed", f"No he podido validar y guardar la ficha y su Paleta. {RETRY}")
    return Result("created", f"¡Ya puedes participar en el [Reto extra {extra}]({link})! 🎨", files)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Procesa una solicitud de Reto extra.")
    parser.add_argument("--body-file", type=Path, required=True, help="Texto de la issue.")
    parser.add_argument("--login", required=True, help="Cuenta de GitHub que abrió la issue.")
    parser.add_argument("--result-file", type=Path, required=True, help="Resultado para el workflow en JSON.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="Raíz del repositorio.")
    args = parser.parse_args(argv)
    result = process_issue(args.body_file.read_text(encoding="utf-8"), login=args.login, root=args.root)
    args.result_file.write_text(json.dumps(asdict(result), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
