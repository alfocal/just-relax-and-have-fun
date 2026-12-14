#!/usr/bin/env python3
"""
scripts/build_gallery.py
Genera el índice `docs/data.json` a partir del contenido de `PixelArt/`, y el feed
Atom de los Retos (`docs/feed.xml`, ver `feed.py`).
No duplica ningún archivo en el repositorio: apunta directamente a `PixelArt/...`.

También revisa que la galería entienda las participaciones (archivos fuente sin
imagen, subcarpetas ignoradas...). Con `--strict` termina con error si encuentra
algún problema: así se valida cada Pull Request.
"""

import argparse
import json
import os
import re
import struct
import subprocess
import sys
import time
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path

import feed

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIXELART_DIR = os.path.join(ROOT_DIR, "PixelArt")
DOCS_DIR = os.path.join(ROOT_DIR, "docs")
DATA_FILE = os.path.join(DOCS_DIR, "data.json")
FEED_FILE = os.path.join(DOCS_DIR, feed.FEED_FILENAME)

IMAGE_EXTENSIONS = {".png", ".gif", ".jpg", ".jpeg", ".webp"}
SOURCE_EXTENSIONS = {".aseprite", ".ase", ".psd", ".kra", ".clip", ".xcf"}

# Sufijos que marcan otra versión del mismo dibujo: gato_32x32.png, gato@8x.png, gato_large.png...
VARIANT_SUFFIX_RE = re.compile(r"[\s_\-@]+(\d+x\d+|x\d+|\d+x|large|grande|big|small|original)$", re.IGNORECASE)
# Timelapse del proceso de dibujo: gato_timelapse.gif, gato-time-lapse_8x.gif...
TIMELAPSE_RE = re.compile(r"[\s_\-@]*time-?lapse", re.IGNORECASE)
# Carpetas duplicadas por el explorador de archivos: "alfocal copia", "alfocal copy 2"...
DUPLICATE_DIR_RE = re.compile(r"\s(copia|copy)(\s\d+)?$", re.IGNORECASE)
# Colores de la paleta, escritos entre comillas invertidas: `#2e222f`
HEX_COLOR_RE = re.compile(r"`(#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3}))`")
# Mención de la Propuesta del Banco de retos: "- Propuesto por @ana", "- Propuesta por @bea"
PROPOSAL_RE = re.compile(r"^[-*]?\s*propuest([oa])\s+por\s+@?([A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)\b", re.IGNORECASE)

REQUEST_RE = re.compile(r"^[-*]?\s*solicitado por @([A-Za-z0-9-]+)$", re.IGNORECASE)

# Problemas encontrados durante la generación: (nivel, ruta relativa, mensaje)
problems = []

def report(level, path, message):
    problems.append((level, os.path.relpath(path, ROOT_DIR), message))

def parse_challenge_md(filepath):
    """Extrae metadatos del challenge.md de forma robusta y flexible."""
    data = {
        "title": "Reto Pixel Art",
        "requestedBy": None,
        "theme": None,
        "dates": "",
        "palette": {
            "name": "Lospec Random",
            "url": "https://lospec.com/palette-list/random",
            "creator": None,
            "colors": []
        },
        # Quien hizo la Propuesta del Tema o de la Paleta, si salieron del Banco de retos
        "proposedBy": {"theme": None, "palette": None},
    }

    if not os.path.exists(filepath):
        return data

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
    except OSError as e:
        print(f"Advertencia al leer {filepath}: {e}")
        return data

    # Campo de primer nivel en el que estamos, para saber de qué es la mención «Propuesto por»
    section = None
    for line in content.splitlines():
        line_str = line.strip()

        request = REQUEST_RE.match(line_str)
        if request:
            data["requestedBy"] = request.group(1)
            continue

        proposal_m = PROPOSAL_RE.match(line_str)
        if proposal_m:
            # Sin campo claro, el género lo dice: «propuesto» (el Tema) o «propuesta» (la Paleta)
            target = section or ("theme" if proposal_m.group(1).lower() == "o" else "palette")
            data["proposedBy"][target] = proposal_m.group(2)
            continue

        # Título: primer encabezado #
        if line_str.startswith("#") and data["title"] == "Reto Pixel Art":
            clean_title = re.sub(r"^#+\s*", "", line_str).strip()
            if clean_title:
                data["title"] = clean_title
            continue

        if ":" not in line_str:
            continue

        key_part, val_part = line_str.split(":", 1)
        # Solo letras: "- **💡 Tema" -> "tema", "- Creador de la paleta" -> "creadordelapaleta"
        key = re.sub(r"[\W\d_]+", "", key_part.lower())
        if line.startswith("-"):
            section = "theme" if key.startswith("tema") else "palette" if key.startswith("paleta") else None

        # "Autor de la paleta" es la forma antigua: los challenge.md pasados no se reescriben
        if key.startswith(("creadordelapaleta", "autordelapaleta")):
            val = val_part.replace("*", "").strip()
            if val:
                data["palette"]["creator"] = val
        elif key.startswith("tema"):
            val = val_part.replace("*", "").strip()
            if val:
                data["theme"] = val
        elif key.startswith("fecha"):
            val = val_part.replace("*", "").strip()
            if val:
                data["dates"] = val
        elif key.startswith("paleta"):
            rest = val_part.strip()
            link_m = re.search(r"\[([^\]]+)\]\((https?://[^\)]+)\)", rest)
            if link_m:
                data["palette"]["name"] = link_m.group(1).strip()
                data["palette"]["url"] = link_m.group(2).strip()
            else:
                clean_name = rest.replace("*", "").strip()
                if clean_name:
                    data["palette"]["name"] = clean_name

    unique_colors = []
    for color in HEX_COLOR_RE.findall(content):
        c = color.lower()
        if c not in unique_colors:
            unique_colors.append(c)
    data["palette"]["colors"] = unique_colors

    return data

def palette_file_text(colors):
    """Contenido de un archivo de paleta JASC-PAL (el mismo formato que el .pal de Lospec)."""
    lines = ["JASC-PAL", "0100", str(len(colors))]
    for color in colors:
        digits = color[1:]
        if len(digits) == 3:  # #abc -> #aabbcc
            digits = "".join(d * 2 for d in digits)
        lines.append(" ".join(str(int(digits[i:i + 2], 16)) for i in (0, 2, 4)))
    return "\n".join(lines) + "\n"

def sync_palette_file(week_path, rel_dir, palette):
    """Crea o actualiza el .pal del Reto y devuelve su entrada para data.json (None si no hay colores)."""
    week_dir = Path(week_path)
    file_info = None
    filename = None
    if palette["colors"]:
        filename = palette_download_name(palette["name"])
        path = week_dir / filename
        expected = palette_file_text(palette["colors"]).replace("\n", "\r\n").encode("ascii")
        if not path.exists() or path.read_bytes() != expected:
            path.write_bytes(expected)
            report("aviso", path, "Paleta generada desde challenge.md: se guardará sola en el repositorio al llegar a main.")
        file_info = {"filename": filename, "path": f"{rel_dir}/{filename}"}

    for previous in week_dir.glob("*.pal"):
        if previous.name != filename and previous.is_file():
            previous.unlink()
    return file_info

def palette_download_name(palette_name):
    """Nombre con el que se descarga el .pal (galería y Release): "N (L) ES" -> n-l-es.pal"""
    ascii_name = unicodedata.normalize("NFKD", palette_name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-") or "paleta"
    return f"{slug}.pal"

def image_size(filepath):
    """Devuelve (ancho, alto) de un PNG o GIF, o None si no se puede leer."""
    try:
        with open(filepath, "rb") as f:
            header = f.read(24)
    except OSError:
        return None
    if len(header) >= 24 and header.startswith(b"\x89PNG\r\n\x1a\n") and header[12:16] == b"IHDR":
        return struct.unpack(">II", header[16:24])
    if len(header) >= 10 and header[:6] in (b"GIF87a", b"GIF89a"):
        return struct.unpack("<HH", header[6:10])
    return None

def gif_frame_count(filepath):
    """Cuenta los fotogramas de un GIF recorriendo sus bloques (0 si no se puede leer)."""
    try:
        with open(filepath, "rb") as f:
            data = f.read()
    except OSError:
        return 0
    if len(data) < 13 or data[:6] not in (b"GIF87a", b"GIF89a"):
        return 0

    pos = 13
    if data[10] & 0x80:  # Tabla de colores global
        pos += 3 * 2 ** ((data[10] & 0x07) + 1)

    frames = 0
    while pos < len(data):
        block = data[pos]
        if block == 0x21:  # Extensión: introductor + etiqueta
            pos += 2
        elif block == 0x2C and pos + 10 < len(data):  # Fotograma: descriptor (+ tabla local) + código LZW
            frames += 1
            packed = data[pos + 9]
            pos += 10
            if packed & 0x80:
                pos += 3 * 2 ** ((packed & 0x07) + 1)
            pos += 1
        else:  # Fin del archivo (0x3B) o datos inesperados
            break
        # Saltar los sub-bloques de datos hasta el terminador de tamaño 0
        while pos < len(data) and data[pos]:
            pos += data[pos] + 1
        pos += 1
    return frames

def design_name(filename):
    """Nombre del diseño al que pertenece un archivo: sin extensión ni sufijos de tamaño o de timelapse."""
    stem = os.path.splitext(filename)[0]
    return VARIANT_SUFFIX_RE.sub("", TIMELAPSE_RE.sub("", stem)) or stem

def git_arrivals():
    """Devuelve {ruta: fecha} con el momento en que cada archivo de PixelArt/ llegó según git (también los ya borrados).

    Sigue los renombrados: quien cambia el nombre de su carpeta conserva su sitio.
    Necesita el historial completo: en un clon superficial todo parece llegar a la vez.
    """
    try:
        output = subprocess.run(
            ["git", "log", "--reverse", "--topo-order", "--full-history", "-M", "-z",
             "--name-status", "--format=%at", "--", "PixelArt"],
            cwd=ROOT_DIR, capture_output=True, check=True, encoding="utf-8", errors="replace"
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        report("aviso", ROOT_DIR, "No se pudo leer el historial de git: las obras se ordenan por nombre.")
        return {}

    arrivals = {}
    timestamp = None
    tokens = iter(output.split("\0"))
    for token in tokens:
        status = token.strip()
        if status.isdigit():
            timestamp = int(status)
        elif status == "A":
            path = next(tokens)
            arrivals[path] = min(arrivals.get(path, timestamp), timestamp)
        elif status.startswith("R"):
            old, new = next(tokens), next(tokens)
            arrivals[new] = min(arrivals.get(old, timestamp), arrivals.get(new, timestamp))
        elif status:
            next(tokens)  # M, D o T: no cambian la fecha de llegada
    return arrivals

def oldest_arrival(paths, arrivals):
    """Fecha del archivo más antiguo de la lista. Lo que aún no está en git llega ahora, así que va al final."""
    return min((arrivals[path] for path in paths if path in arrivals), default=int(time.time()))

def build_submission(author, author_path, rel_dir, arrivals):
    """Agrupa los archivos de un autor en obras: una imagen principal, su GIF, su timelapse, sus versiones y sus fuentes."""
    images = []
    timelapses = []
    sources = []

    for fname in sorted(os.listdir(author_path)):
        if fname.startswith("."):
            continue
        fpath = os.path.join(author_path, fname)
        if os.path.isdir(fpath):
            report("error", fpath, "Las subcarpetas se ignoran: pon los archivos directamente en la carpeta del autor.")
            continue

        ext = os.path.splitext(fname)[1].lower()
        entry = {"filename": fname, "path": f"{rel_dir}/{fname}"}

        if ext in IMAGE_EXTENSIONS:
            size = image_size(fpath)
            if size:
                entry["width"], entry["height"] = size
            if ext == ".gif" and gif_frame_count(fpath) > 1:
                entry["animated"] = True
            if TIMELAPSE_RE.search(os.path.splitext(fname)[0]):
                timelapses.append(entry)
            else:
                images.append(entry)
        elif ext in SOURCE_EXTENSIONS:
            sources.append(entry)

    # gato.png, gato_32x32.png y gato.gif son el mismo dibujo: se muestra la versión
    # estática más grande y el GIF animado (si lo hay) se ve al pulsar un botón
    groups = {}
    for img in images:
        groups.setdefault(design_name(img["filename"]).lower(), []).append(img)

    def area(img):
        return img.get("width", 0) * img.get("height", 0)

    artworks = {}
    for key, group in groups.items():
        still = [i for i in group if not i.get("animated")]
        animated = [i for i in group if i.get("animated")]
        # Si solo hay GIF, es la imagen principal y la web muestra su primer fotograma
        main = max(still or animated, key=area)
        animation = max(animated, key=area) if still and animated else None
        artworks[key] = {
            "name": design_name(main["filename"]),
            "image": main,
            "animation": animation,
            "timelapse": None,
            "variants": [i for i in group if i is not main and i is not animation],
            "sources": []
        }

    def owner(entry):
        """Obra a la que acompaña un timelapse o un archivo fuente (None si no se sabe)."""
        key = design_name(entry["filename"]).lower()
        if key in artworks:
            return artworks[key]
        if len(artworks) == 1:
            # Con un único diseño no hay duda de a qué imagen pertenece
            return next(iter(artworks.values()))
        return None

    # gato_timelapse.gif acompaña a gato.png; si hay varios, el más grande y el resto para descargar
    for timelapse in sorted(timelapses, key=area, reverse=True):
        artwork = owner(timelapse)
        if artwork is None:
            report("error", os.path.join(author_path, timelapse["filename"]),
                   "No hay ninguna imagen con el mismo nombre: llama igual al timelapse y a su imagen (p. ej. gato.png + gato_timelapse.gif).")
        elif artwork["timelapse"] is None:
            artwork["timelapse"] = timelapse
        else:
            artwork["variants"].append(timelapse)

    # gato.aseprite acompaña a gato.png
    for src in sources:
        artwork = owner(src)
        if artwork is None:
            report("error", os.path.join(author_path, src["filename"]),
                   "No hay ninguna imagen con el mismo nombre: llama igual al archivo fuente y a su imagen (p. ej. gato.png + gato.aseprite).")
        else:
            artwork["sources"].append(src)

    if not artworks:
        report("error", author_path, "No hay ninguna imagen (.png, .gif...) en la carpeta del autor.")
        return None

    # Cada obra llega con su archivo más antiguo; la primera del autor, con lo primero que
    # hubo en su carpeta, aunque ya no esté (quien borra y vuelve a subir conserva su sitio)
    for artwork in artworks.values():
        files = [artwork["image"], artwork["animation"], artwork["timelapse"], *artwork["variants"], *artwork["sources"]]
        artwork["arrivedAt"] = oldest_arrival([f["path"] for f in files if f], arrivals)
    first = min(artworks.values(), key=lambda a: a["arrivedAt"])
    first["arrivedAt"] = min(first["arrivedAt"], oldest_arrival([p for p in arrivals if p.startswith(f"{rel_dir}/")], arrivals))

    return {
        "author": author,
        "artworks": list(artworks.values())
    }

def iso_week_exists(year, week_num):
    try:
        date.fromisocalendar(int(year), week_num, 1)
        return True
    except ValueError:
        return False

def check_bank():
    """Da error si el Banco de retos está mal formado: el sorteo del lunes no podría leerlo."""
    import bank  # aquí y no arriba: bank.py importa este módulo para leer los challenge.md
    try:
        bank.load_bank(ROOT_DIR)
    except bank.BankError as err:
        report("error", str(err.path), f"Banco de retos mal formado: {err.reason}")

def parse_extra(value):
    """Número de Reto extra válido en los formularios o None si está fuera del cupo."""
    return int(value) if value in ("1", "2", "3") else None


def extra_path(week_path, number):
    return week_path / "_extras" / str(number)


def extra_problem(meta):
    """La galería y el bot reconocen un extra solo cuando la ficha está completa."""
    if not meta["requestedBy"]:
        return "Falta la línea «Solicitado por @usuario» del Reto extra."
    if not meta["theme"] or not meta["dates"]:
        return "Falta el Tema o las fechas del Reto extra."
    palette = meta["palette"]
    if not palette["colors"] or not re.fullmatch(
        r"https?://lospec\.com/palette-list/(?!random/?$)[A-Za-z0-9_-]+/?", palette["url"], re.I
    ):
        return "El Reto extra necesita una Paleta con enlace de Lospec y colores HEX."
    return None


def extra_directories(week_path):
    """Solo admite fichas consecutivas a partir de un Reto principal publicado."""
    extras = week_path / "_extras"
    if not extras.is_dir():
        if extras.exists():
            report("error", extras, "Se reserva _extras para la carpeta de los Retos extra.")
        return
    expected = 1
    for path in sorted(extras.iterdir()):
        if path.name.startswith("."):
            continue
        if parse_extra(path.name) != expected:
            report("error", path, "Usa solo las carpetas _extras/1, 2 y 3 en orden, sin saltos.")
        elif not (week_path / "challenge.md").is_file():
            report("error", path, "Falta la ficha del Reto principal de esta semana.")
        elif not (path / "challenge.md").is_file():
            report("error", path, "Falta el challenge.md del Reto extra.")
        else:
            yield expected, path
            expected += 1


def build_challenge(directory, year, week, extra, arrivals):
    """Genera los datos de un Reto sin mezclar Paletas ni Obras de otros Retos."""
    rel_dir = directory.relative_to(ROOT_DIR).as_posix()
    challenge_md = directory / "challenge.md"
    meta = parse_challenge_md(challenge_md)
    if extra:
        problem = extra_problem(meta)
        if problem:
            report("error", challenge_md, problem)
            return None
    if not challenge_md.exists():
        report("aviso", directory, "Falta challenge.md: se usarán un tema y una paleta genéricos.")
        meta["palette"]["file"] = None
    else:
        meta["palette"]["file"] = sync_palette_file(directory, rel_dir, meta["palette"])

    submissions = []
    for path in sorted(directory.iterdir()):
        author = path.name
        if not path.is_dir() or author.startswith("."):
            continue
        if author.lower() == "_extras":
            if extra or author != "_extras":
                report("error", path, "El nombre _extras se reserva para los Retos extra de la semana.")
            continue
        if DUPLICATE_DIR_RE.search(author):
            report("aviso", path, "Carpeta ignorada: parece una copia duplicada.")
            continue
        submission = build_submission(author, path, f"{rel_dir}/{author}", arrivals)
        if submission:
            submissions.append(submission)

    return {
        **meta,
        "theme": meta["theme"] or "Libre",
        "year": year,
        "week": week,
        "weekNumber": int(re.sub(r"\D", "", week) or 0),
        "extra": extra,
        "submissions": submissions,
    }


def build_gallery():
    """Genera docs/data.json y docs/feed.xml, y devuelve el número de errores encontrados."""
    print("🎨 Construyendo índice de la galería Pixel Art...")
    os.makedirs(DOCS_DIR, exist_ok=True)

    challenges = []
    # Retos del feed: solo las semanas con challenge.md, de más nueva a más antigua
    feed_challenges = []

    if not os.path.exists(PIXELART_DIR):
        print(f"No se encontró el directorio {PIXELART_DIR}")
        return 0

    arrivals = git_arrivals()
    check_bank()

    # Buscar años en PixelArt (carpetas numéricas)
    years = sorted([d for d in os.listdir(PIXELART_DIR) if os.path.isdir(os.path.join(PIXELART_DIR, d)) and d.isdigit()], reverse=True)

    for year in years:
        year_path = os.path.join(PIXELART_DIR, year)
        weeks = sorted([w for w in os.listdir(year_path) if os.path.isdir(os.path.join(year_path, w)) and w.lower().startswith("w")],
                       key=lambda x: int(re.sub(r"\D", "", x) or 0), reverse=True)

        for week in weeks:
            week_path = Path(year_path) / week
            principal = build_challenge(week_path, year, week, 0, arrivals)
            challenges.append(principal)
            if (week_path / "challenge.md").is_file() and iso_week_exists(year, principal["weekNumber"]):
                feed_challenges.append({
                    **principal,
                    "arrivedAt": arrivals.get(f"PixelArt/{year}/{week}/challenge.md"),
                })

            for extra, directory in extra_directories(week_path):
                entry = build_challenge(directory, year, week, extra, arrivals)
                if entry is None:
                    break
                challenges.append(entry)

    now = datetime.now(timezone.utc)
    gallery_data = {
        "generatedAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "totalWeeks": sum(c["extra"] == 0 for c in challenges),
        "totalChallenges": len(challenges),
        "totalSubmissions": sum(len(c["submissions"]) for c in challenges),
        "totalArtworks": sum(len(s["artworks"]) for c in challenges for s in c["submissions"]),
        "challenges": challenges
    }

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(gallery_data, f, indent=2, ensure_ascii=False)

    with open(FEED_FILE, "w", encoding="utf-8") as f:
        f.write(feed.render_feed(feed_challenges, now=now))

    nojekyll_path = os.path.join(DOCS_DIR, ".nojekyll")
    if not os.path.exists(nojekyll_path):
        with open(nojekyll_path, "w", encoding="utf-8") as f:
            f.write("# NoJekyll\n")

    print(f"✅ Índice generado en {DATA_FILE}")
    print(f"📡 Feed de los Retos generado en {FEED_FILE}")
    print(f"📊 Estadísticas: {gallery_data['totalWeeks']} semanas, {gallery_data['totalChallenges']} Retos, {gallery_data['totalArtworks']} Obras.")

    print_problems()
    return sum(1 for level, _, _ in problems if level == "error")

def print_problems():
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for level, path, message in problems:
        if in_actions:
            # Anotaciones que GitHub muestra junto a los archivos de la Pull Request
            command = "error" if level == "error" else "warning"
            print(f"::{command} file={path}::{message}")
        else:
            icon = "❌" if level == "error" else "⚠️"
            print(f"{icon} {path}: {message}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Genera docs/data.json y revisa las participaciones.")
    parser.add_argument("--strict", action="store_true", help="Termina con error si alguna participación tiene problemas.")
    args = parser.parse_args()

    errors = build_gallery()
    if args.strict and errors:
        print(f"🚫 {errors} error(es): revisa los mensajes de arriba.")
        sys.exit(1)
