#!/usr/bin/env python3
"""
scripts/participation_issue.py
Participación por issue: a partir del formulario `.github/ISSUE_TEMPLATE/participar.yml`,
descarga los adjuntos, coloca la Obra en la carpeta del Autor dentro del Reto elegido
y la valida con el constructor de la galería en modo estricto.

`process_issue()` no habla con GitHub: recibe el texto de la issue, la asociación de quien
la abrió (y su usuario, para la carpeta por defecto) y un descargador, y devuelve los
archivos colocados y el mensaje para la issue. El workflow
`.github/workflows/participation-issue.yml` hace el commit, el despliegue y los comentarios.

Uso en el workflow:
    python3 scripts/participation_issue.py --body-file issue.md --association COLLABORATOR --login alfocal
"""

import argparse
import io
import os
import re
import subprocess
import sys
import urllib.request
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from build_gallery import SOURCE_EXTENSIONS, TIMELAPSE_RE, design_name, extra_path, parse_extra
from public_urls import REPO_URL, week_url

ROOT_DIR = Path(__file__).resolve().parent.parent

# Resultado: publicada (commit y cierre), por corregir (comentario y la issue sigue abierta)
# o rechazada (no es colaborador: se cierra sin tocar nada)
PUBLISHED = "published"
NEEDS_FIX = "needs_fix"
REJECTED = "rejected"

# Asociaciones de GitHub con permiso de escritura: solo sus issues se publican
COLLABORATOR_ASSOCIATIONS = {"OWNER", "MEMBER", "COLLABORATOR"}
GUIDE_URL = f"{REPO_URL}/blob/main/PixelArt/README.md#-cómo-participar-y-subir-tu-obra"

# Etiquetas de los campos del formulario (los `label` de participar.yml)
FIELD_WEEK = "Semana"
FIELD_EXTRA = "Reto extra"
FIELD_FOLDER = "Carpeta"
FIELD_NAME = "Nombre de la Obra"
FIELD_IMAGE = "Imagen"
FIELD_TIMELAPSE = "Timelapse"
FIELD_SOURCE = "Archivo fuente (.zip)"
FIELDS = [FIELD_WEEK, FIELD_EXTRA, FIELD_FOLDER, FIELD_NAME, FIELD_IMAGE, FIELD_TIMELAPSE, FIELD_SOURCE]
# Lo que GitHub escribe en un campo que se deja vacío
NO_RESPONSE = "_No response_"

MADRID = ZoneInfo("Europe/Madrid")
# «2026/w50», «2026-W50», «w50», «50», «Semana 50»...
WEEK_RE = re.compile(r"(?:(\d{4})\s*[/\-\s]?\s*)?(?:w|semana\s*)?(\d{1,2})", re.IGNORECASE)
# La misma regla que la hoja de participación (FOLDER_PATTERN en docs/app.js)
FOLDER_RE = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]*")
# Caracteres que no pueden ir en un nombre de archivo (en algún sistema) ni en una ruta
UNSAFE_NAME_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')
MAX_NAME_LENGTH = 80

# Adjuntos que GitHub guarda al arrastrar un archivo a la issue (imágenes en assets, el resto en files)
ATTACHMENT_RE = re.compile(r"https://github\.com/user-attachments/(?:assets|files)/[^\s\"'<>()\[\]]+")
MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024
# Firmas de los formatos de imagen que entiende la galería (IMAGE_EXTENSIONS en build_gallery.py)
IMAGE_SIGNATURES = [
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"GIF87a", ".gif"),
    (b"GIF89a", ".gif"),
    (b"\xff\xd8\xff", ".jpg"),
]

GALLERY_ERROR_RE = re.compile(r"^::error file=(.*?)::(.*)$", re.MULTILINE)
RETRY_HINT = "Edita la issue para corregirlo (el nombre, la semana, el Reto extra, la carpeta o los adjuntos) y lo vuelvo a intentar."

NOT_COLLABORATOR_MESSAGE = (
    "¡Gracias por querer participar! 🎨\n\n"
    "La participación por issue solo está abierta a los colaboradores del repositorio, "
    "y esta cuenta todavía no lo es, así que cierro la issue sin publicar nada.\n\n"
    "Puedes participar igualmente de dos formas:\n"
    "- Pide acceso al dueño del repositorio y, cuando seas colaborador, abre una nueva issue de participación.\n"
    "- O abre una Pull Request con tu carpeta y tus archivos.\n\n"
    f"Todo está explicado en la [guía para participar]({GUIDE_URL})."
)


@dataclass
class Result:
    status: str
    message: str
    files: list = field(default_factory=list)
    commit_message: str = ""


class Problem(Exception):
    """Algo que el Autor puede arreglar editando la issue."""


def parse_fields(body):
    """{etiqueta: valor} de un cuerpo de issue con secciones `### Etiqueta`; los vacíos son ''."""
    fields = {}
    for section in re.split(r"^### ", (body or "").replace("\r\n", "\n"), flags=re.MULTILINE)[1:]:
        label, _, value = section.partition("\n")
        value = value.strip()
        fields[label.strip()] = "" if value == NO_RESPONSE else value
    return fields


def parse_week(text, now):
    """(año, semana) de lo escrito en el campo Semana; vacío = la semana ISO actual en España."""
    current_year, current_week, _ = now.astimezone(MADRID).isocalendar()
    text = text.strip()
    if not text:
        return current_year, current_week
    match = WEEK_RE.fullmatch(text)
    if not match:
        return None
    year = int(match.group(1) or current_year)
    week = int(match.group(2))
    return (year, week) if 1 <= week <= 53 else None


def find_week_dir(root, year, week):
    """Carpeta de la semana del Reto (admite `w5` además de `w05`), o None si no existe."""
    year_dir = Path(root) / "PixelArt" / str(year)
    if not year_dir.is_dir():
        return None
    for candidate in sorted(year_dir.iterdir()):
        digits = re.sub(r"\D", "", candidate.name)
        if candidate.is_dir() and candidate.name.lower().startswith("w") and digits and int(digits) == week:
            return candidate
    return None


def clean_name(text):
    """Nombre de la Obra apto para nombre de archivo: sin caracteres de ruta y con un solo espacio."""
    name = " ".join(UNSAFE_NAME_RE.sub(" ", text).split()).lstrip(".").strip()
    return name[:MAX_NAME_LENGTH].strip()


def image_extension(data):
    for signature, ext in IMAGE_SIGNATURES:
        if data.startswith(signature):
            return ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def attachments(text):
    return list(dict.fromkeys(ATTACHMENT_RE.findall(text or "")))


def fetch(download, url, field_label):
    try:
        return download(url)
    except Exception as error:  # el descargador real puede fallar de muchas formas (red, 404, tamaño)
        raise Problem(f"No he podido descargar el adjunto del campo **{field_label}** ({url}): {error}. "
                      "Vuelve a adjuntarlo arrastrándolo al campo.")


def source_from_zip(data):
    """(extensión, bytes) del único archivo fuente del .zip; ignora carpetas y basura del sistema."""
    allowed = ", ".join(f"`{ext}`" for ext in sorted(SOURCE_EXTENSIONS))
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = [
                info for info in archive.infolist()
                if not info.is_dir()
                and not info.filename.startswith("__MACOSX/")
                and not Path(info.filename).name.startswith(".")
                and Path(info.filename).suffix.lower() in SOURCE_EXTENSIONS
            ]
            if len(members) != 1:
                raise Problem(f"El `.zip` del campo **{FIELD_SOURCE}** tiene que llevar un único archivo fuente "
                              f"({allowed}) y lleva {len(members)}.")
            [member] = members
            if member.file_size > MAX_DOWNLOAD_BYTES:
                raise Problem(f"El archivo fuente del `.zip` es demasiado grande (más de {MAX_DOWNLOAD_BYTES // 2**20} MB).")
            return Path(member.filename).suffix.lower(), archive.read(member)
    except zipfile.BadZipFile:
        raise Problem(f"El adjunto del campo **{FIELD_SOURCE}** no es un `.zip`: comprime tu archivo fuente "
                      f"({allowed}) en un `.zip` y adjúntalo.")


def collect_files(fields, name, download):
    """{nombre de archivo: bytes} de la Obra a partir de los adjuntos, o Problem."""
    files = {}
    images = attachments(fields.get(FIELD_IMAGE))
    if not images:
        raise Problem(f"Falta la imagen de la Obra: arrástrala al campo **{FIELD_IMAGE}** (PNG o GIF).")
    for url in images:
        data = fetch(download, url, FIELD_IMAGE)
        ext = image_extension(data)
        if ext is None:
            raise Problem(f"El adjunto del campo **{FIELD_IMAGE}** no es una imagen: sube un PNG o un GIF.")
        if f"{name}{ext}" in files:
            raise Problem(f"En el campo **{FIELD_IMAGE}** hay dos imágenes `{ext}`: adjunta una sola imagen "
                          "de cada tipo (por ejemplo, el PNG y su GIF animado). Para otra Obra, abre otra issue.")
        files[f"{name}{ext}"] = data

    timelapses = attachments(fields.get(FIELD_TIMELAPSE))
    if len(timelapses) > 1:
        raise Problem(f"En el campo **{FIELD_TIMELAPSE}** va un solo GIF.")
    for url in timelapses:
        data = fetch(download, url, FIELD_TIMELAPSE)
        ext = image_extension(data)
        if ext is None:
            raise Problem(f"El adjunto del campo **{FIELD_TIMELAPSE}** no es una imagen: súbelo como GIF.")
        files[f"{name}-timelapse{ext}"] = data

    sources = attachments(fields.get(FIELD_SOURCE))
    if len(sources) > 1:
        raise Problem(f"En el campo **{FIELD_SOURCE}** va un solo `.zip`.")
    for url in sources:
        ext, data = source_from_zip(fetch(download, url, FIELD_SOURCE))
        files[f"{name}{ext}"] = data
    return files


def gallery_errors(root):
    """[(ruta, mensaje)] de los errores del constructor de la galería en modo estricto.

    Si el constructor falla sin decir por qué (se rompe), lanza RuntimeError: no es cosa del Autor.
    """
    env = {**os.environ, "GITHUB_ACTIONS": "true"}  # sus anotaciones son fáciles de leer
    run = subprocess.run(
        [sys.executable, str(Path(root) / "scripts" / "build_gallery.py"), "--strict"],
        cwd=root, env=env, capture_output=True, encoding="utf-8",
    )
    errors = GALLERY_ERROR_RE.findall(run.stdout)
    if run.returncode != 0 and not errors:
        raise RuntimeError(f"build_gallery.py falló sin anotar errores:\n{run.stdout}\n{run.stderr}")
    return errors


def remove_placed(root, placed):
    """Deshace lo colocado: borra los archivos y la carpeta del Autor si se queda vacía."""
    for rel_path in placed:
        (Path(root) / rel_path).unlink(missing_ok=True)
    if placed:
        folder = (Path(root) / placed[0]).parent
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def needs_fix(problems):
    lines = "\n".join(f"- {problem}" for problem in problems)
    return Result(NEEDS_FIX, f"No he podido publicar tu Obra todavía:\n\n{lines}\n\n{RETRY_HINT}")


def process_issue(body, *, association, login, download, root, now):
    """Coloca y valida la Obra de una issue de participación y devuelve el Result para la issue."""
    if association not in COLLABORATOR_ASSOCIATIONS:
        return Result(REJECTED, NOT_COLLABORATOR_MESSAGE)

    root = Path(root)
    fields = parse_fields(body)
    problems = []

    extra_text = fields.get(FIELD_EXTRA, "")
    extra = parse_extra(extra_text) if extra_text else 0
    parsed_week = parse_week(fields.get(FIELD_WEEK, ""), now)
    if parsed_week is None:
        problems.append(f"No entiendo la semana «{fields[FIELD_WEEK]}»: escríbela como `2026/w50` "
                        "o déjala vacía para la semana actual.")
    else:
        year, week = parsed_week
        challenge_dir = find_week_dir(root, year, week)
        if challenge_dir is None:
            problems.append(f"No hay ningún Reto en la semana {week} de {year}: revisa la semana "
                            "o déjala vacía para la semana actual.")
        elif extra is None:
            problems.append("Escribe 1, 2 o 3 en **Reto extra** o deja el campo vacío para el Reto principal.")
        elif extra:
            challenge_dir = extra_path(challenge_dir, extra)
            if not (challenge_dir / "challenge.md").is_file():
                problems.append(f"El Reto extra {extra} de la semana {week} de {year} aún no está publicado.")

    # La carpeta escrita se respeta tal cual; la de por defecto es el usuario en minúsculas
    folder = fields.get(FIELD_FOLDER, "").strip().lstrip("@") or login.lower()
    if folder.lower() == "_extras":
        problems.append("La carpeta `_extras` está reservada para los Retos extra. Usa tu carpeta de Autor.")
    elif not FOLDER_RE.fullmatch(folder):
        problems.append(f"La carpeta «{folder}» no vale: escribe solo su nombre (letras, números, `-`, `_` y `.`), "
                        "o déjala vacía para usar tu usuario de GitHub.")

    name = clean_name(fields.get(FIELD_NAME, ""))
    if not name:
        problems.append(f"Falta el nombre de la Obra en el campo **{FIELD_NAME}**.")
    elif TIMELAPSE_RE.search(name):
        problems.append("El nombre de la Obra no puede incluir «timelapse»: la galería tomaría la imagen por un Timelapse.")

    if problems:
        return needs_fix(problems)

    author_dir = challenge_dir / folder
    rel_dir = author_dir.relative_to(root).as_posix()
    # Una Obra con el mismo nombre (aunque sea otra extensión o tamaño) se mezclaría con esta
    key = design_name(f"{name}.png").lower()
    if author_dir.is_dir():
        taken = sorted(f.name for f in author_dir.iterdir() if f.is_file() and design_name(f.name).lower() == key)
        if taken:
            listed = ", ".join(f"`{t}`" for t in taken)
            return needs_fix([f"Ya hay una Obra con ese nombre en `{rel_dir}/` ({listed}): ponle otro nombre a la tuya."])

    try:
        files = collect_files(fields, name, download)
    except Problem as problem:
        return needs_fix([str(problem)])

    placed = []
    for filename, data in files.items():
        target = author_dir / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        placed.append(target.relative_to(root).as_posix())

    try:
        errors = gallery_errors(root)
    except RuntimeError:
        remove_placed(root, placed)
        raise
    if errors:
        remove_placed(root, placed)
        # Un error fuera de la carpeta del Autor ya estaba en main: no es cosa suya
        return needs_fix([
            f"La galería no entiende `{path}`: {message}"
            + ("" if path.startswith(f"{rel_dir}/") else " (no está en tu carpeta: avisa al dueño del repositorio)")
            for path, message in errors
        ])

    listing = "\n".join(f"- `{path}`" for path in placed)
    message = (
        f"¡Obra publicada! 🎉 **{name}** ya está en tu carpeta:\n\n{listing}\n\n"
        f"Aparecerá en la galería en cuanto termine el despliegue (unos minutos): {week_url(year, week, extra)}"
    )
    return Result(PUBLISHED, message, placed, f"W{week:02d} - {name} de {folder}")


def download_attachment(url):
    """Descarga un adjunto de issue (en un repositorio público no hace falta autenticarse)."""
    request = urllib.request.Request(url, headers={"User-Agent": "just-relax-and-have-fun-participacion"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(MAX_DOWNLOAD_BYTES + 1)
    if len(data) > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"pesa más de {MAX_DOWNLOAD_BYTES // 2**20} MB")
    return data


def write_github_output(path, outputs):
    """Salidas para el workflow, todas con delimitador porque el mensaje ocupa varias líneas."""
    with open(path, "a", encoding="utf-8") as f:
        for key, value in outputs.items():
            delimiter = f"FIN_{uuid.uuid4().hex}"
            f.write(f"{key}<<{delimiter}\n{value}\n{delimiter}\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Coloca y valida la Obra de una issue de participación.")
    parser.add_argument("--body-file", required=True, help="Archivo con el texto de la issue.")
    parser.add_argument("--association", required=True, help="author_association de la issue (OWNER, COLLABORATOR...).")
    parser.add_argument("--login", required=True, help="Usuario de GitHub de quien abrió la issue.")
    parser.add_argument("--root", default=str(ROOT_DIR), help="Raíz del repositorio (por defecto, la de este script).")
    args = parser.parse_args(argv)

    body = Path(args.body_file).read_text(encoding="utf-8")
    result = process_issue(body, association=args.association, login=args.login,
                           download=download_attachment, root=Path(args.root), now=datetime.now(timezone.utc))

    print(f"Resultado: {result.status}")
    print(result.message)
    if os.environ.get("GITHUB_OUTPUT"):
        write_github_output(os.environ["GITHUB_OUTPUT"], {
            "estado": result.status,
            "mensaje": result.message,
            "archivos": "\n".join(result.files),
            "commit": result.commit_message,
        })


if __name__ == "__main__":
    main()
