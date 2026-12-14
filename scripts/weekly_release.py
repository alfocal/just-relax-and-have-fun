"""
scripts/weekly_release.py
Etiqueta, título, notas y nombre del `.pal` adjunto de la GitHub Release de un Reto,
calculados a partir de su `challenge.md` (parte del Aviso semanal).

Lo usan el generador semanal (que los deja en `GITHUB_OUTPUT`) y la creación de las
Releases de semanas pasadas, así que las dos dan exactamente lo mismo.
"""

from dataclasses import dataclass
from pathlib import Path
import re
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_gallery  # noqa: E402
from public_urls import REPO_URL, week_url  # noqa: E402

RULES_URL = f"{REPO_URL}/blob/main/PixelArt/README.md"
WEEK_FOLDER_RE = re.compile(r"^w(\d{1,2})$")


@dataclass(frozen=True)
class WeeklyRelease:
    tag: str
    title: str
    notes: str
    # Nombre del archivo de la Paleta (el mismo que en la galería); None si la ficha no tiene colores
    asset_name: str | None


def release_tag(year: int, week: int) -> str:
    """Etiqueta de la Release de un Reto: `2026-w51`."""
    return f"{int(year)}-w{int(week):02d}"


def _year_and_week(challenge_path: Path) -> tuple[int, int]:
    """Año y semana a partir de la ruta `PixelArt/<año>/w<semana>/challenge.md`."""
    week_match = WEEK_FOLDER_RE.match(challenge_path.parent.name)
    year_name = challenge_path.parent.parent.name
    if not week_match or not year_name.isdigit():
        raise ValueError(f"La ruta no sigue PixelArt/<año>/w<semana>/challenge.md: {challenge_path}")
    return int(year_name), int(week_match.group(1))


def release_for_challenge(challenge_path: Path | str) -> WeeklyRelease:
    """Calcula la Release de un Reto a partir de su `challenge.md`."""
    path = Path(challenge_path)
    year, week = _year_and_week(path)
    meta = build_gallery.parse_challenge_md(str(path))
    theme = meta["theme"] or "Libre"
    palette = meta["palette"]
    colors = palette["colors"]
    asset_name = build_gallery.palette_download_name(palette["name"]) if colors else None

    lines = []
    if meta["dates"]:
        lines.append(f"- **Fechas**: {meta['dates']}")
    proposed_by = meta["proposedBy"]
    # Mención de la Propuesta si el Tema o la Paleta salieron del Banco de retos (GitHub avisa a quien la hizo)
    theme_mention = f", propuesto por @{proposed_by['theme']}" if proposed_by["theme"] else ""
    palette_mention = f", propuesta por @{proposed_by['palette']}" if proposed_by["palette"] else ""
    lines.append(f"- **Tema**: {theme}{theme_mention}")
    lines.append("- **Lienzo**: 32 × 32 px")
    count = len(colors)
    count_text = f" ({count} {'color' if count == 1 else 'colores'})" if count else ""
    lines.append(f"- **Paleta**: [{palette['name']}]({palette['url']}){count_text}{palette_mention}")
    if palette.get("creator"):
        lines.append(f"- **Creador de la Paleta**: {palette['creator']}")
    if colors:
        lines.append("- **Colores (HEX)**: " + ", ".join(f"`{color}`" for color in colors))
    lines.append("")
    if asset_name:
        lines.append(f"La Paleta va adjunta como `{asset_name}`: impórtala en tu editor.")
        lines.append("")
    lines.append(f"Mira las Obras de la semana en la galería: {week_url(year, week)}")
    lines.append(f"¿Primera vez? Cómo participar: {RULES_URL}")

    return WeeklyRelease(
        tag=release_tag(year, week),
        title=f"Semana {week} ({year}) — {theme}",
        notes="\n".join(lines),
        asset_name=asset_name,
    )
