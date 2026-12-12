#!/usr/bin/env python3
"""
scripts/proposals.py
Aceptación de Propuestas para el Banco de retos.

Interpreta una issue del formulario «Proponer Tema o Paleta» y decide si la
Propuesta entra en el Banco (`evaluate_proposal`, función pura con el cliente
HTTP inyectado). Lo lanza `.github/workflows/aceptar-propuesta.yml` cuando alguien
con permiso de escritura pone la etiqueta `aceptada`:

    python3 scripts/proposals.py --body-file issue.md --author ana --issue 12 --comment-file comentario.md

Si la acepta, guarda el Banco nuevo y sale con 0; si no, sale con `EXIT_REJECTED`
sin tocar el Banco. En los dos casos deja en `--comment-file` el comentario para la issue.
"""

import argparse
from dataclasses import dataclass, replace
import os
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from bank import (  # noqa: E402
    BANK_PATH, Bank, BankEntry, BankError, UsedInChallenges, load_bank, normalize_theme, palette_key,
    save_bank, used_in_challenges,
)
from public_urls import REPO_URL  # noqa: E402
from generate_challenge import LOSPEC_BASE_URL as LOSPEC_PALETTES_URL, default_http_get, fetch_lospec_palette  # noqa: E402

# Etiquetas de los campos de `.github/ISSUE_TEMPLATE/proponer-tema-o-paleta.yml`:
# GitHub escribe cada respuesta bajo `### <etiqueta>`.
FIELD_KIND = "Tipo"
FIELD_VALUE = "Propuesta"
FIELD_PAIRED_PALETTE = "Paleta para el Tema"
FIELD_WHY = "Por qué te gusta"
KIND_THEME = "Tema"
KIND_PALETTE = "Paleta"
KIND_PAIR = "Tema y Paleta"
NO_RESPONSE = "_No response_"
ACCEPTED_LABEL = "aceptada"
EXIT_REJECTED = 3


@dataclass(frozen=True)
class Accepted:
    """La Propuesta entra en el Banco: `bank` es el Banco nuevo y `entry`, lo que se añade."""
    bank: Bank
    entry: BankEntry
    kind: str
    description: str  # «el Tema «Brújula»» o «la Paleta [Resurrect 64](…) de Kerrie Lake (64 colores)»


@dataclass(frozen=True)
class Rejected:
    """La Propuesta no entra: `reason` explica por qué a quien la hizo."""
    reason: str


def parse_issue_form(body: str) -> dict[str, str]:
    """Respuestas del formulario por etiqueta (las vacías, como cadena vacía)."""
    fields: dict[str, str] = {}
    current = None
    lines: list[str] = []

    def close():
        # Manda la primera aparición: un `### Propuesta` escrito en «Por qué te gusta» no la cambia
        if current is not None:
            fields.setdefault(current, "\n".join(lines).strip())

    for line in (body or "").replace("\r\n", "\n").split("\n"):
        if line.startswith("### "):
            close()
            current = line[4:].strip()
            lines = []
        elif current is not None:
            lines.append(line)
    close()
    return {k: ("" if v == NO_RESPONSE else v) for k, v in fields.items()}


def evaluate_proposal(issue_body: str, *, author: str, issue: int, bank: Bank, used: UsedInChallenges, http_get):
    """Decide si la Propuesta de la issue entra en el Banco.

    Recibe el texto de la issue, quién la abrió y su número, el Banco actual, lo que ya
    salió en algún Reto (`bank.used_in_challenges`) y el cliente HTTP con el que se
    comprueba la Paleta en Lospec. Devuelve `Accepted` con el Banco nuevo o `Rejected`
    con el motivo, sin escribir nada.
    """
    fields = parse_issue_form(issue_body)
    kind = fields.get(FIELD_KIND, "")
    value = fields.get(FIELD_VALUE, "").strip()
    if kind not in (KIND_THEME, KIND_PALETTE, KIND_PAIR):
        return Rejected(f"Elige «{KIND_THEME}», «{KIND_PALETTE}» o «{KIND_PAIR}» en «{FIELD_KIND}».")
    if not value:
        return Rejected(f"Falta la Propuesta en el campo «{FIELD_VALUE}».")
    if "\n" in value:
        return Rejected(f"La Propuesta tiene que ir en una sola línea (en «{FIELD_VALUE}»).")
    paired_palette = fields.get(FIELD_PAIRED_PALETTE, "")
    if kind == KIND_PAIR and not paired_palette:
        return Rejected(f"Falta la Paleta de Lospec en «{FIELD_PAIRED_PALETTE}».")
    if "\n" in paired_palette:
        return Rejected(f"Escribe un solo enlace o slug de Lospec en «{FIELD_PAIRED_PALETTE}».")
    if kind != KIND_PAIR and paired_palette:
        return Rejected(f"Para proponer un Tema con su Paleta, elige «{KIND_PAIR}» en «{FIELD_KIND}».")

    proposer = author.strip().lstrip("@")
    if kind != KIND_PALETTE:
        theme = " ".join(value.split())
        conflict = _theme_conflict(theme, bank, used)
        if conflict:
            return conflict
        entry = BankEntry(theme, proposer, issue)
        description = f"el Tema «{theme}»"

    if kind != KIND_THEME:
        palette = _proposal_palette(paired_palette or value, bank, used, http_get)
        if isinstance(palette, Rejected):
            return palette
        creator = f" de {palette.creator}" if palette.creator else ""
        palette_description = f"la Paleta [{palette.name}]({palette.url}){creator} ({len(palette.colors)} colores)"
        if kind == KIND_PAIR:
            entry = replace(entry, paired_palette=palette.slug)
            description += f" con {palette_description}"
        else:
            entry = BankEntry(palette.slug, proposer, issue)
            description = palette_description

    if kind == KIND_PALETTE:
        updated = replace(bank, palettes=bank.palettes + (entry,))
    else:
        updated = replace(bank, themes=bank.themes + (entry,))
    return Accepted(updated, entry, kind, description)


def _theme_conflict(theme: str, bank: Bank, used: UsedInChallenges) -> Rejected | None:
    key = normalize_theme(theme)
    if key in used.themes:
        return Rejected(f"El Tema «{theme}» ya salió en un Reto.")
    for existing in bank.themes:
        if normalize_theme(existing.value) == key:
            return Rejected(f"El Tema «{theme}» ya está en el Banco de retos{_since(existing)}.")
    return None


def _proposal_palette(value: str, bank: Bank, used: UsedInChallenges, http_get):
    key = palette_key(value)
    if key in used.palettes:
        return Rejected(f"La Paleta «{value}» ya salió en un Reto.")
    for existing in bank.palettes:
        if palette_key(existing.value) == key:
            return Rejected(f"La Paleta «{value}» ya está en el Banco de retos{_since(existing)}.")
    for existing in bank.themes:
        if existing.paired_palette and palette_key(existing.paired_palette) == key:
            return Rejected(f"La Paleta «{value}» ya está en el Banco de retos{_since(existing)}.")
    try:
        return fetch_lospec_palette(slug=value, http_get=http_get)
    except RuntimeError:
        return Rejected(
            f"No encuentro la Paleta «{value}» en Lospec (o Lospec no respondió). "
            f"Comprueba que el enlace abre la paleta en {LOSPEC_PALETTES_URL} o escribe solo su slug "
            "(lo que va después de `palette-list/`)."
        )


def _since(entry: BankEntry) -> str:
    """« (Propuesta #12 de @ana)», para que se vea cuál es la que ya está."""
    issue = f" #{entry.issue}" if entry.issue else ""
    return f" (Propuesta{issue} de @{entry.proposed_by})"


def accepted_comment(result: Accepted) -> str:
    """Comentario de la issue cuando la Propuesta entra en el Banco."""
    return (
        f"✅ ¡Gracias, @{result.entry.proposed_by}! {result.description[0].upper()}{result.description[1:]} "
        f"ya está en el [Banco de retos]({REPO_URL}/blob/main/{BANK_PATH.as_posix()}).\n\n"
        "Cuando salga tu Propuesta en el sorteo, el Reto mencionará tu usuario.\n"
    )


def rejected_comment(result: Rejected) -> str:
    """Comentario de la issue cuando la Propuesta no puede entrar en el Banco."""
    return (
        f"❌ No he podido añadir esta Propuesta al Banco de retos: {result.reason}\n\n"
        f"Quito la etiqueta `{ACCEPTED_LABEL}`. Si tiene arreglo, edita la issue y avisa para que "
        "vuelvan a ponérsela; si no, puedes abrir otra Propuesta.\n"
    )


def main(argv: list[str] | None = None, *, http_get=None) -> int:
    parser = argparse.ArgumentParser(description="Acepta una Propuesta para el Banco de retos.")
    parser.add_argument("--body-file", required=True, help="Archivo con el texto de la issue.")
    parser.add_argument("--author", required=True, help="Usuario de GitHub que abrió la issue.")
    parser.add_argument("--issue", required=True, type=int, help="Número de la issue.")
    parser.add_argument("--comment-file", required=True, help="Dónde dejar el comentario para la issue.")
    parser.add_argument("--root", help=argparse.SUPPRESS)  # raíz del repositorio (para las pruebas)
    args = parser.parse_args(argv)

    root_dir = Path(args.root) if args.root else SCRIPT_DIR.parent
    try:
        current = load_bank(root_dir)
    except BankError as err:
        prefix = "::error::" if os.environ.get("GITHUB_ACTIONS") == "true" else "Error: "
        print(f"{prefix}{err}", file=sys.stderr)
        return 1

    result = evaluate_proposal(
        Path(args.body_file).read_text(encoding="utf-8"),
        author=args.author,
        issue=args.issue,
        bank=current,
        used=used_in_challenges(root_dir / "PixelArt"),
        http_get=http_get or default_http_get,
    )
    comment_path = Path(args.comment_file)
    if isinstance(result, Rejected):
        comment_path.write_text(rejected_comment(result), encoding="utf-8")
        print(f"Propuesta #{args.issue} rechazada: {result.reason}")
        return EXIT_REJECTED

    save_bank(root_dir, result.bank)
    comment_path.write_text(accepted_comment(result), encoding="utf-8")
    print(f"Propuesta #{args.issue} aceptada: {result.description}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
