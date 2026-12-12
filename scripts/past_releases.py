"""
scripts/past_releases.py
Crea, una sola vez, las GitHub Releases de los Retos ya celebrados (parte del Aviso semanal).

Para cada semana con `challenge.md` que aún no tiene Release, de la más antigua a la más nueva,
crea la etiqueta `AAAA-wSS` en el commit que añadió su `challenge.md` y publica la Release con
el mismo título, notas y `.pal` adjunto que la Release semanal (`weekly_release.py`). La semana
más nueva queda como latest. Volver a ejecutarlo no crea ni modifica nada.

Uso:
    python3 scripts/past_releases.py --dry-run   # solo muestra lo que haría
    python3 scripts/past_releases.py             # crea las Releases (necesita `gh` con sesión iniciada)
"""

import argparse
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
import tempfile

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_gallery  # noqa: E402
import weekly_release  # noqa: E402
from weekly_release import WeeklyRelease  # noqa: E402


@dataclass(frozen=True)
class PlannedRelease:
    release: WeeklyRelease
    sha: str
    # Solo la semana más nueva con challenge.md, y solo si aún no tenía Release
    latest: bool
    # Contenido del `.pal` adjunto (JASC-PAL, el mismo que `palette.pal`); None si la ficha no tiene colores
    asset_text: str | None


@dataclass(frozen=True)
class Plan:
    releases: list[PlannedRelease]
    # (etiqueta, motivo) de las semanas sin Release que no se pueden crear
    skipped: list[tuple[str, str]]


def _challenges_by_week(pixelart_dir: Path) -> list[Path]:
    """Los `challenge.md` de `PixelArt/<año>/w<semana>/`, de la semana más antigua a la más nueva."""
    found = []
    for path in Path(pixelart_dir).glob("*/w*/challenge.md"):
        try:
            year, week = weekly_release._year_and_week(path)
        except ValueError:
            continue
        found.append(((year, week), path))
    return [path for _, path in sorted(found)]


def _asset_text(challenge_path: Path) -> str | None:
    colors = build_gallery.parse_challenge_md(str(challenge_path))["palette"]["colors"]
    return build_gallery.palette_file_text(colors) if colors else None


def plan_past_releases(pixelart_dir, *, existing_tags, added_commit) -> Plan:
    """Decide qué Releases crear, sin tocar Git ni GitHub.

    `existing_tags`: etiquetas de las Releases que ya existen.
    `added_commit(ruta)`: SHA del commit que añadió ese `challenge.md`, o None si no está en Git.
    """
    releases = []
    skipped = []
    challenges = _challenges_by_week(pixelart_dir)
    for path in challenges:
        release = weekly_release.release_for_challenge(path)
        if release.tag in existing_tags:
            continue
        sha = added_commit(path)
        if not sha:
            skipped.append((release.tag, f"no se encontró en Git el commit que añadió {path}"))
            continue
        releases.append(PlannedRelease(
            release=release, sha=sha, latest=path == challenges[-1], asset_text=_asset_text(path),
        ))
    return Plan(releases=releases, skipped=skipped)


# --- Git y GitHub (`gh`) ---------------------------------------------------------------

def git_added_commit(path: Path) -> str | None:
    """SHA del commit que añadió el archivo (el más antiguo, si se añadió más de una vez)."""
    output = subprocess.run(
        ["git", "log", "--diff-filter=A", "--format=%H", "--", str(path)],
        cwd=ROOT_DIR, capture_output=True, check=True, encoding="utf-8",
    ).stdout.split()
    return output[-1] if output else None


def gh_existing_tags() -> set[str]:
    """Etiquetas de las Releases que ya existen en el repositorio."""
    output = subprocess.run(
        ["gh", "release", "list", "--limit", "1000", "--json", "tagName", "--jq", ".[].tagName"],
        cwd=ROOT_DIR, capture_output=True, check=True, encoding="utf-8",
    ).stdout
    return set(output.split())


def gh_create_release(item: PlannedRelease, asset_path: Path | None) -> None:
    """Crea la etiqueta en `item.sha` y publica la Release, como el job `release` del workflow semanal."""
    release = item.release
    command = [
        "gh", "release", "create", release.tag,
        "--target", item.sha,
        "--title", release.title,
        "--notes", release.notes,
        "--latest" if item.latest else "--latest=false",
    ]
    if asset_path:
        command.append(str(asset_path))
    subprocess.run(command, cwd=ROOT_DIR, check=True)


def _describe(item: PlannedRelease) -> str:
    release = item.release
    text = f"{release.tag} en {item.sha}: «{release.title}»"
    if release.asset_name:
        text += f", con {release.asset_name} adjunto"
    if item.latest:
        text += " (latest)"
    return text


def main(argv=None, *, existing_tags=gh_existing_tags, added_commit=git_added_commit,
         create_release=gh_create_release) -> int:
    parser = argparse.ArgumentParser(
        description="Crea las GitHub Releases de los Retos ya celebrados que aún no la tienen."
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="Muestra las Releases que se crearían sin crear nada.")
    parser.add_argument("--pixelart", default=str(ROOT_DIR / "PixelArt"), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    try:
        tags = existing_tags()
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"❌ No se pudo leer la lista de Releases con gh: {error}", file=sys.stderr)
        return 1

    plan = plan_past_releases(Path(args.pixelart), existing_tags=tags, added_commit=added_commit)
    for tag, reason in plan.skipped:
        print(f"⚠️ {tag}: {reason}; no se crea su Release.")

    if not plan.releases:
        print("ℹ️ No hay Releases que crear: las semanas con challenge.md ya tienen la suya.")
        return 0

    if args.dry_run:
        print("Releases que se crearían, de la más antigua a la más nueva:")
        for item in plan.releases:
            print(f"- {_describe(item)}")
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        for item in plan.releases:
            asset_path = None
            if item.release.asset_name and item.asset_text:
                # Una carpeta por semana: varias pueden compartir el nombre del .pal
                folder = Path(tmp) / item.release.tag
                folder.mkdir()
                asset_path = folder / item.release.asset_name
                # Saltos de línea CRLF, como `palette.pal` y los .pal de Lospec
                with open(asset_path, "w", encoding="ascii", newline="\r\n") as f:
                    f.write(item.asset_text)
            try:
                create_release(item, asset_path)
            except (OSError, subprocess.CalledProcessError) as error:
                print(f"❌ No se pudo crear la Release {item.release.tag}: {error}", file=sys.stderr)
                return 1
            print(f"✅ Release {_describe(item)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
