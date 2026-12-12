#!/usr/bin/env python3
"""
scripts/generate_challenge.py
Genera el reto semanal en `PixelArt/<año>/w<semana>/challenge.md` y su `palette.pal`.
"""

import argparse
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import Enum
import json
import os
from pathlib import Path
import random
import re
import sys
import unicodedata
import uuid
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_gallery  # noqa: E402
from public_urls import REPO_URL  # noqa: E402
import weekly_release  # noqa: E402

LOSPEC_BASE_URL = "https://lospec.com/palette-list"
LOSPEC_RANDOM_URL = f"{LOSPEC_BASE_URL}/random"
RANDOM_WORD_API_URL = "https://random-word-api.herokuapp.com/word?lang=es&number=10"
DEFAULT_WORDS_FILE = SCRIPT_DIR / "words_es.txt"
DEFAULT_TIMEZONE = ZoneInfo("Europe/Madrid")
HTTP_TIMEOUT_SECONDS = 15
REDIRECT_STATUSES = (301, 302, 303, 307, 308)
USER_AGENT = f"just-relax-and-have-fun/1.0 (+{REPO_URL})"
HEX_DIGITS_RE = re.compile(r"^#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")
SLUG_PATH_RE = re.compile(r"/palette-list/([a-zA-Z0-9_-]+)/?$")
SPANISH_WORD_RE = re.compile(r"^[a-zA-ZáéíóúüñÁÉÍÓÚÜÑ]{3,20}$")

MONTHS_ES = (
    "Enero",
    "Febrero",
    "Marzo",
    "Abril",
    "Mayo",
    "Junio",
    "Julio",
    "Agosto",
    "Septiembre",
    "Octubre",
    "Noviembre",
    "Diciembre",
)


@dataclass(frozen=True)
class WeekInfo:
    year: int
    week: int
    folder: str
    dates: str
    title: str


def _format_spanish_date(d: date) -> str:
    return f"{d.day} {MONTHS_ES[d.month - 1]} {d.year}"


def week_info(target_date: date) -> WeekInfo:
    """Devuelve año ISO, número de semana, carpeta (`w01`..`w53`) y rango lunes–domingo."""
    iso_year, iso_week, _ = target_date.isocalendar()
    monday = date.fromisocalendar(iso_year, iso_week, 1)
    sunday = monday + timedelta(days=6)
    return WeekInfo(
        year=iso_year,
        week=iso_week,
        folder=f"w{iso_week:02d}",
        dates=f"{_format_spanish_date(monday)} - {_format_spanish_date(sunday)}",
        title=f"🏆 Reto Pixel Art - Semana {iso_week} ({iso_year})",
    )


@dataclass(frozen=True)
class Palette:
    name: str
    slug: str
    url: str
    creator: str
    colors: tuple[str, ...]


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def default_http_get(url: str, *, follow_redirects: bool = True):
    """Realiza un GET HTTP con la librería estándar y devuelve (status, headers, body)."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    opener = (
        urllib.request.build_opener()
        if follow_redirects
        else urllib.request.build_opener(_NoRedirectHandler())
    )
    try:
        with opener.open(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
            return response.status, dict(response.headers.items()), response.read()
    except urllib.error.HTTPError as err:
        if not follow_redirects and err.code in REDIRECT_STATUSES:
            return err.code, dict(err.headers.items()), err.read()
        raise


def _header_get(headers: dict, name: str) -> str:
    lower = name.lower()
    for key, value in headers.items():
        if key.lower() == lower:
            return value
    return ""


def _extract_slug(location_or_slug: str) -> str:
    text = location_or_slug.strip()
    parsed = urllib.parse.urlparse(text)
    match = SLUG_PATH_RE.search(parsed.path)
    candidate = match.group(1) if match else text
    if candidate.lower() != "random" and re.fullmatch(r"[a-zA-Z0-9_-]+", candidate):
        return candidate
    raise ValueError(f"No se pudo extraer el slug de paleta desde: {location_or_slug!r}")


def _normalize_colors(raw_colors) -> tuple[str, ...]:
    if not isinstance(raw_colors, list):
        return ()
    normalized = []
    for item in raw_colors:
        if not isinstance(item, str):
            continue
        match = HEX_DIGITS_RE.match(item.strip())
        if not match:
            continue
        digits = match.group(1).lower()
        if len(digits) == 3:
            digits = "".join(ch * 2 for ch in digits)
        hex_color = f"#{digits}"
        if hex_color not in normalized:
            normalized.append(hex_color)
    return tuple(normalized)


def _palette_key(url_or_slug: str) -> str:
    """Identificador normalizado de una paleta (slug en minúsculas si es de Lospec)."""
    try:
        return _extract_slug(url_or_slug).lower()
    except ValueError:
        return url_or_slug.strip().rstrip("/").lower()


def fetch_lospec_palette(
    used_urls=(),
    *,
    slug: str | None = None,
    http_get=None,
    max_attempts: int = 10,
) -> Palette:
    """Obtiene una paleta de Lospec (aleatoria o por slug/URL) evitando repetir las ya usadas."""
    getter = http_get or default_http_get
    used_keys = {_palette_key(u) for u in used_urls if u}
    explicit = slug is not None
    attempts = 1 if explicit else max(1, max_attempts)
    last_error = None

    for _ in range(attempts):
        try:
            if explicit:
                resolved_slug = _extract_slug(slug)
            else:
                status, headers, _ = getter(LOSPEC_RANDOM_URL, follow_redirects=False)
                if status not in REDIRECT_STATUSES:
                    raise RuntimeError(f"Lospec respondió con estado inesperado {status} al pedir una paleta aleatoria.")
                location = _header_get(headers, "Location")
                resolved_slug = _extract_slug(location)

            palette_url = f"{LOSPEC_BASE_URL}/{resolved_slug}"
            if not explicit and resolved_slug.lower() in used_keys:
                last_error = f"Paleta repetida: {palette_url}"
                continue

            status, _, body = getter(f"{palette_url}.json", follow_redirects=True)
            if status != 200:
                raise RuntimeError(f"Lospec respondió con estado {status} para {resolved_slug}.json")

            payload = json.loads(body.decode("utf-8"))
            name = str(payload.get("name") or "").strip()
            creator = str(payload.get("author") or "").strip()
            colors = _normalize_colors(payload.get("colors"))
            if not name or not colors:
                raise RuntimeError(f"Paleta inválida en Lospec ({resolved_slug}): falta nombre o colores.")

            return Palette(
                name=name,
                slug=resolved_slug,
                url=palette_url,
                creator=creator,
                colors=colors,
            )
        except Exception as err:
            last_error = str(err)
            if explicit:
                break

    raise RuntimeError(f"No se pudo obtener una paleta válida de Lospec: {last_error}")


class CreateStatus(str, Enum):
    CREATED = "created"
    ALREADY_EXISTS = "already_exists"
    DRY_RUN = "dry_run"


@dataclass(frozen=True)
class CreateResult:
    status: CreateStatus
    week: WeekInfo
    challenge_path: Path
    palette_path: Path
    theme: str
    palette: Palette | None
    markdown: str

    @property
    def created(self) -> bool:
        return self.status is CreateStatus.CREATED

    @property
    def reason(self) -> str:
        return self.status.value


def _normalize_theme_key(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(ch for ch in folded if not unicodedata.combining(ch))


def _format_theme(word: str, *, preserve_case: bool = False) -> str:
    cleaned = word.strip()
    if not cleaned:
        return ""
    if preserve_case and cleaned != cleaned.lower():
        return cleaned
    return cleaned[0].upper() + cleaned[1:].lower()


def _existing_history(pixelart_dir: Path) -> tuple[set[str], set[str]]:
    """Recoge temas y URLs de paletas ya usados en PixelArt/<año>/<semana>/challenge.md."""
    used_themes: set[str] = set()
    used_palette_urls: set[str] = set()
    if not pixelart_dir.exists():
        return used_themes, used_palette_urls

    for challenge_md in sorted(pixelart_dir.glob("*/*/challenge.md")):
        meta = build_gallery.parse_challenge_md(str(challenge_md))
        theme = meta.get("theme") or ""
        if theme and theme != "Libre":
            used_themes.add(_normalize_theme_key(theme))
        palette_url = (meta.get("palette") or {}).get("url") or ""
        if palette_url and palette_url.rstrip("/") != LOSPEC_RANDOM_URL:
            used_palette_urls.add(_palette_key(palette_url))
    return used_themes, used_palette_urls


def _find_existing_challenge(pixelart_dir: Path, info: WeekInfo) -> Path | None:
    """Comprueba si la semana ya existe (tanto `w01` como la forma sin cero `w1`)."""
    candidates = [info.folder]
    unpadded = f"w{info.week}"
    if unpadded not in candidates:
        candidates.append(unpadded)
    for folder in candidates:
        path = pixelart_dir / str(info.year) / folder / "challenge.md"
        if path.exists():
            return path
    return None


def _load_local_words(words_file: Path) -> list[str]:
    if not words_file.exists():
        return []
    words = []
    for raw_line in words_file.read_text(encoding="utf-8").splitlines():
        word = raw_line.strip()
        if not word or word.startswith("#"):
            continue
        words.append(word)
    return words


def _fetch_word_from_api(used_themes: set[str], *, http_get) -> str | None:
    try:
        status, _, body = http_get(RANDOM_WORD_API_URL, follow_redirects=True)
        if status != 200:
            return None
        payload = json.loads(body.decode("utf-8"))
        if not isinstance(payload, list):
            return None
        for item in payload:
            if not isinstance(item, str):
                continue
            word = item.strip()
            if not SPANISH_WORD_RE.fullmatch(word):
                continue
            if _normalize_theme_key(word) in used_themes:
                continue
            return _format_theme(word)
    except Exception:
        return None
    return None


def _select_theme(
    used_themes: set[str],
    *,
    override_theme: str | None,
    words_file: Path,
    http_get,
    rng: random.Random,
) -> str:
    if override_theme is not None and override_theme.strip():
        return _format_theme(override_theme, preserve_case=True)

    api_word = _fetch_word_from_api(used_themes, http_get=http_get)
    if api_word:
        return api_word

    local_words = _load_local_words(words_file)
    if not local_words:
        raise RuntimeError(
            f"La API de palabras aleatorias no respondió y no hay palabras de respaldo en {words_file}."
        )
    unused = [w for w in local_words if _normalize_theme_key(w) not in used_themes]
    pool = unused or local_words
    return _format_theme(rng.choice(pool), preserve_case=True)


def render_challenge_md(info: WeekInfo, theme: str, palette: Palette) -> str:
    """Genera el Markdown de `challenge.md` con el formato oficial de la galería."""
    count = len(palette.colors)
    color_unit = "color" if count == 1 else "colores"
    hex_inline = ", ".join(f"`{color}`" for color in palette.colors)

    lines = [
        f"# {info.title}",
        "",
        f"- **📅 Fechas:** {info.dates}",
        f"- **💡 Tema:** **{theme}**",
        "- **📏 Tamaño:** 32 × 32 píxeles",
        f"- **🎨 Paleta:** [{palette.name}]({palette.url}) ({count} {color_unit})",
    ]
    if palette.creator:
        lines.append(f"  - Creador de la paleta: {palette.creator}")
    lines.extend([
        f"  - Colores (HEX): {hex_inline}",
        "  - Restricción: Utilizar únicamente los colores de la paleta asignada para la semana.",
        "",
        "---",
        "",
        "## 🎨 Muestra de Paleta",
        "| Color | Código HEX |",
        "| :--- | :--- |",
    ])
    for idx, color in enumerate(palette.colors, start=1):
        lines.append(f"| Color {idx} | `{color}` |")
    lines.extend([
        "",
        "---",
        "",
        "## 👥 Participaciones",
        "Las obras de los participantes se irán enlazando aquí conforme se añadan mediante Pull Request:",
        "",
        "- *(Todavía no hay participaciones. ¡Anímate a ser la primera persona!)*",
    ])
    return "\n".join(lines) + "\n"


def create_weekly_challenge(
    root_dir: Path | str,
    target_date: date,
    *,
    theme: str | None = None,
    palette_slug: str | None = None,
    words_file: Path | str | None = None,
    http_get=None,
    rng: random.Random | None = None,
    dry_run: bool = False,
) -> CreateResult:
    """Genera `PixelArt/<año>/w<semana>/challenge.md` y `palette.pal` de forma idempotente."""
    root = Path(root_dir)
    pixelart_dir = root / "PixelArt"
    info = week_info(target_date)
    week_dir = pixelart_dir / str(info.year) / info.folder
    challenge_path = week_dir / "challenge.md"
    palette_path = week_dir / build_gallery.PALETTE_FILENAME

    existing = _find_existing_challenge(pixelart_dir, info)
    if existing is not None:
        return CreateResult(
            status=CreateStatus.ALREADY_EXISTS,
            week=info,
            challenge_path=existing,
            palette_path=existing.parent / build_gallery.PALETTE_FILENAME,
            theme="",
            palette=None,
            markdown="",
        )

    used_themes, used_palette_urls = _existing_history(pixelart_dir)
    getter = http_get or default_http_get
    resolved_words_file = Path(words_file) if words_file is not None else DEFAULT_WORDS_FILE
    resolved_rng = rng if rng is not None else random.Random()

    chosen_theme = _select_theme(
        used_themes,
        override_theme=theme,
        words_file=resolved_words_file,
        http_get=getter,
        rng=resolved_rng,
    )
    palette = fetch_lospec_palette(
        used_urls=used_palette_urls,
        slug=palette_slug.strip() if palette_slug and palette_slug.strip() else None,
        http_get=getter,
    )
    markdown = render_challenge_md(info, chosen_theme, palette)

    if dry_run:
        return CreateResult(
            status=CreateStatus.DRY_RUN,
            week=info,
            challenge_path=challenge_path,
            palette_path=palette_path,
            theme=chosen_theme,
            palette=palette,
            markdown=markdown,
        )

    week_dir.mkdir(parents=True, exist_ok=True)
    challenge_path.write_text(markdown, encoding="utf-8", newline="\n")
    pal_text = build_gallery.palette_file_text(palette.colors)
    with open(palette_path, "w", encoding="ascii", newline="\r\n") as f:
        f.write(pal_text)

    return CreateResult(
        status=CreateStatus.CREATED,
        week=info,
        challenge_path=challenge_path,
        palette_path=palette_path,
        theme=chosen_theme,
        palette=palette,
        markdown=markdown,
    )


def _write_github_output(output_path: str, values: dict[str, str]) -> None:
    """Añade salidas al GITHUB_OUTPUT: `clave=valor`, o con delimitador si el valor tiene varias líneas."""
    with open(output_path, "a", encoding="utf-8") as f:
        for key, value in values.items():
            text = str(value).replace("\r", "")
            if "\n" in text:
                delimiter = f"FIN_{uuid.uuid4().hex}"
                f.write(f"{key}<<{delimiter}\n{text}\n{delimiter}\n")
            else:
                f.write(f"{key}={text}\n")


def main(argv: list[str] | None = None, *, http_get=None) -> int:
    parser = argparse.ArgumentParser(
        description="Genera el reto semanal de pixel art (challenge.md y palette.pal)."
    )
    parser.add_argument(
        "--date",
        help="Fecha de referencia (YYYY-MM-DD). Por defecto, hoy en hora de España (Europe/Madrid).",
    )
    parser.add_argument("--theme", help="Palabra tema manual (opcional).")
    parser.add_argument("--palette", help="Slug o URL de paleta en Lospec (opcional).")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Muestra el challenge.md que se generaría sin escribir archivos.",
    )
    parser.add_argument("--root", help=argparse.SUPPRESS)  # raíz del repositorio (para las pruebas)
    args = parser.parse_args(argv)

    if args.date:
        target_date = date.fromisoformat(args.date)
    else:
        target_date = datetime.now(DEFAULT_TIMEZONE).date()

    root_dir = Path(args.root) if args.root else SCRIPT_DIR.parent
    result = create_weekly_challenge(
        root_dir,
        target_date,
        theme=args.theme,
        palette_slug=args.palette,
        http_get=http_get,
        dry_run=args.dry_run,
    )

    github_output = os.environ.get("GITHUB_OUTPUT")
    rel_challenge = os.path.relpath(result.challenge_path, root_dir)
    rel_palette = os.path.relpath(result.palette_path, root_dir)
    if github_output:
        outputs = {
            "created": "true" if result.created else "false",
            "year": str(result.week.year),
            "week": str(result.week.week),
            "folder": result.week.folder,
            "theme": result.theme,
            "challenge_path": rel_challenge,
            "palette_path": rel_palette,
        }
        if result.status is not CreateStatus.DRY_RUN:
            # También si el Reto ya existía: así el workflow crea la Release si le falta
            release = weekly_release.release_for_challenge(result.challenge_path)
            outputs.update({
                "release_tag": release.tag,
                "release_title": release.title,
                "release_notes": release.notes,
                "release_asset": release.asset_name or "",
            })
        _write_github_output(github_output, outputs)

    if result.status is CreateStatus.ALREADY_EXISTS:
        print(f"ℹ️ El reto de {result.week.year}/{result.week.folder} ya existe en {rel_challenge}; no se modifica.")
        return 0

    if result.status is CreateStatus.DRY_RUN:
        print(result.markdown, end="")
        return 0

    print(f"✅ Reto generado en {rel_challenge} y {rel_palette}")
    print(f"   Tema: {result.theme} | Paleta: {result.palette.name} ({result.palette.url})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
