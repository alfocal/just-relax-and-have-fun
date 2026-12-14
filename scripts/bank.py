"""
scripts/bank.py
Banco de retos: Temas y Paletas propuestos para los Retos principales.

Vive en `banco/retos.json`, con dos listas que empiezan vacías:

    {
      "temas":   [{"tema": "Brújula", "paleta": "pico-8", "propuesto_por": "ana", "issue": 12}],
      "paletas": [{"paleta": "resurrect-64", "propuesto_por": "bea", "issue": 13}]
    }

Lo que ya ha salido en un Reto no se apunta en ningún sitio: se deduce de los
`challenge.md` publicados (`used_in_challenges`). Lo usan ambos sorteos y
la aceptación de Propuestas (`scripts/proposals.py`), que lo escribe con `save_bank`.
"""

from dataclasses import dataclass
from itertools import chain
import json
from pathlib import Path
import re
import sys
import unicodedata
import urllib.parse

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_gallery  # noqa: E402

BANK_PATH = Path("banco") / "retos.json"
LOSPEC_RANDOM_URL = "https://lospec.com/palette-list/random"
SLUG_PATH_RE = re.compile(r"/palette-list/([a-zA-Z0-9_-]+)/?$")
SLUG_RE = re.compile(r"[a-zA-Z0-9_-]+")


class BankError(ValueError):
    """El Banco de retos está mal formado: `reason` dice qué le pasa a `path`."""

    def __init__(self, path: Path, reason: str):
        super().__init__(f"{path}: {reason}")
        self.path = path
        self.reason = reason


@dataclass(frozen=True)
class BankEntry:
    """Un Tema o una Paleta. Un Tema puede llevar el slug de la Paleta que se propuso con él."""
    value: str
    proposed_by: str
    issue: int | None
    paired_palette: str | None = None


@dataclass(frozen=True)
class Bank:
    themes: tuple[BankEntry, ...] = ()
    palettes: tuple[BankEntry, ...] = ()


@dataclass(frozen=True)
class UsedInChallenges:
    """Temas (normalizados con `normalize_theme`) y Paletas (con `palette_key`) que ya salieron."""
    themes: frozenset[str]
    palettes: frozenset[str]


def normalize_theme(text: str) -> str:
    """Clave para comparar Temas: sin tildes, mayúsculas ni espacios de más."""
    folded = unicodedata.normalize("NFKD", text.casefold())
    without_marks = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return " ".join(without_marks.split())


def lospec_slug(url_or_slug: str) -> str:
    """Slug de Lospec a partir de un enlace (`https://lospec.com/palette-list/x`) o del propio slug."""
    text = url_or_slug.strip()
    match = SLUG_PATH_RE.search(urllib.parse.urlparse(text).path)
    candidate = match.group(1) if match else text
    if candidate.lower() != "random" and SLUG_RE.fullmatch(candidate):
        return candidate
    raise ValueError(f"No se pudo extraer el slug de paleta desde: {url_or_slug!r}")


def palette_key(url_or_slug: str) -> str:
    """Clave para comparar Paletas: el slug de Lospec en minúsculas (o el enlace, si no es de Lospec)."""
    try:
        return lospec_slug(url_or_slug).lower()
    except ValueError:
        return url_or_slug.strip().rstrip("/").lower()


def _entries(raw, field: str, path: Path) -> tuple[BankEntry, ...]:
    if not isinstance(raw, list):
        raise BankError(path, f"«{field}s» debe ser una lista.")
    entries = []
    for position, item in enumerate(raw, start=1):
        value = item.get(field) if isinstance(item, dict) else None
        user = item.get("propuesto_por") if isinstance(item, dict) else None
        if not isinstance(value, str) or not value.strip() or not isinstance(user, str) or not user.strip():
            raise BankError(path, f"la entrada {position} de «{field}s» necesita «{field}» y «propuesto_por».")
        issue = item.get("issue")
        paired_palette = None
        if field == "tema" and "paleta" in item:
            paired_palette = item["paleta"]
            if not isinstance(paired_palette, str) or not paired_palette.strip():
                raise BankError(path, f"la entrada {position} de «temas» necesita una Paleta válida.")
            paired_palette = paired_palette.strip()
        entries.append(BankEntry(
            value=value.strip(),
            proposed_by=user.strip().lstrip("@"),
            issue=issue if isinstance(issue, int) else None,
            paired_palette=paired_palette,
        ))
    return tuple(entries)


def load_bank(root_dir: Path | str) -> Bank:
    """Lee el Banco de retos del repositorio; sin archivo, un Banco vacío. Lanza BankError si está mal formado."""
    path = Path(root_dir) / BANK_PATH
    if not path.exists():
        return Bank()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise BankError(path, f"JSON no válido ({err}).") from err
    if not isinstance(payload, dict):
        raise BankError(path, "debe ser un objeto con las listas «temas» y «paletas».")
    return Bank(
        themes=_entries(payload.get("temas", []), "tema", path),
        palettes=_entries(payload.get("paletas", []), "paleta", path),
    )


def _raw_entries(entries: tuple[BankEntry, ...], field: str) -> list[dict]:
    raw = []
    for entry in entries:
        item = {field: entry.value, "propuesto_por": entry.proposed_by}
        if entry.paired_palette is not None:
            item["paleta"] = entry.paired_palette
        if entry.issue is not None:
            item["issue"] = entry.issue
        raw.append(item)
    return raw


def save_bank(root_dir: Path | str, bank: Bank) -> Path:
    """Escribe el Banco de retos en `banco/retos.json`, en el formato que lee `load_bank`."""
    path = Path(root_dir) / BANK_PATH
    payload = {"temas": _raw_entries(bank.themes, "tema"), "paletas": _raw_entries(bank.palettes, "paleta")}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def used_in_challenges(pixelart_dir: Path | str) -> UsedInChallenges:
    """Temas y Paletas de todos los Retos principales y extra publicados."""
    themes: set[str] = set()
    palettes: set[str] = set()
    root = Path(pixelart_dir)
    for challenge_md in chain(root.glob("*/*/challenge.md"), root.glob("*/*/_extras/[1-3]/challenge.md")):
        meta = build_gallery.parse_challenge_md(str(challenge_md))
        theme = meta.get("theme") or ""
        if theme:
            themes.add(normalize_theme(theme))
        palette_url = (meta.get("palette") or {}).get("url") or ""
        if palette_url and palette_url.rstrip("/") != LOSPEC_RANDOM_URL:
            palettes.add(palette_key(palette_url))
    return UsedInChallenges(themes=frozenset(themes), palettes=frozenset(palettes))


def unused_themes(bank: Bank, used: UsedInChallenges) -> list[BankEntry]:
    """Temas del Banco que aún no han salido en ningún Reto."""
    return [
        e for e in bank.themes if normalize_theme(e.value) not in used.themes
        and (not e.paired_palette or palette_key(e.paired_palette) not in used.palettes)
    ]


def unused_palettes(bank: Bank, used: UsedInChallenges) -> list[BankEntry]:
    """Paletas del Banco que aún no han salido en ningún Reto."""
    return [e for e in bank.palettes if palette_key(e.value) not in used.palettes]
