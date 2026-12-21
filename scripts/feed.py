"""
scripts/feed.py
Feed Atom 1.0 (RFC 4287) de los Retos, la segunda vía del Aviso semanal junto a
la Release: una entrada por Reto, nunca por Obra. Lo genera el constructor de la
galería en `docs/feed.xml`, al lado de `data.json`.
"""

import xml.etree.ElementTree as ET
from datetime import date, datetime, time, timezone

from public_urls import GALLERY_URL, week_url

FEED_FILENAME = "feed.xml"
FEED_TITLE = "Just Relax and Have Fun"
FEED_SUBTITLE = "Retos semanales de pixel art entre amigos"
# Identificadores estables: no dependen de la dirección de la galería ni de la fecha del build
TAG_PREFIX = "tag:alfocal.github.io,2026:just-relax-and-have-fun:"
FEED_ID = TAG_PREFIX + "feed"
# Un año de Retos: quien se suscribe no empieza con un feed vacío
FEED_LIMIT = 52
ATOM_NS = "http://www.w3.org/2005/Atom"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
# Hora fija para los Retos sin llegada en Git (la del antiguo cron: lunes a las 07:13 UTC)
PUBLISH_TIME = time(7, 13, tzinfo=timezone.utc)


def format_utc(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def challenge_published(challenge):
    """Llegada en Git de su `challenge.md` o, si no consta, el lunes de su semana a `PUBLISH_TIME`."""
    if challenge.get("arrivedAt") is not None:
        return datetime.fromtimestamp(challenge["arrivedAt"], timezone.utc)
    monday = date.fromisocalendar(int(challenge["year"]), challenge["weekNumber"], 1)
    return datetime.combine(monday, PUBLISH_TIME)


def entry_title(challenge):
    """«Semana 50 (2026) — Iglesia», como el título de la Release."""
    return f"Semana {challenge['weekNumber']} ({challenge['year']}) — {challenge['theme']}"


def entry_summary(challenge):
    palette = challenge["palette"]
    proposed_by = challenge.get("proposedBy") or {}
    tema = f"Tema: {challenge['theme']}"
    if proposed_by.get("theme"):
        tema += f", propuesto por @{proposed_by['theme']}"
    parts = [tema]
    colors = len(palette["colors"])
    paleta = f"Paleta: {palette['name']}"
    if colors:
        paleta += f" ({colors} colores)"
    if palette.get("creator"):
        paleta += f", de {palette['creator']}"
    if proposed_by.get("palette"):
        paleta += f", propuesta por @{proposed_by['palette']}"
    parts.append(paleta)
    if challenge.get("dates"):
        parts.append(f"Fechas: {challenge['dates']}")
    return " · ".join(parts)


def render_feed(challenges, *, now):
    """Feed Atom con los últimos `FEED_LIMIT` Retos de `challenges`, que llegan de más nuevo a más antiguo.

    Cada Reto lleva `year`, `weekNumber`, `theme`, `dates`, `palette`, `proposedBy` y `arrivedAt`
    (segundos de la llegada en Git de su `challenge.md`, o `None`).
    """
    challenges = challenges[:FEED_LIMIT]
    published = [challenge_published(c) for c in challenges]

    ET.register_namespace("", ATOM_NS)
    feed = ET.Element(f"{{{ATOM_NS}}}feed", {XML_LANG: "es"})

    def add(parent, tag, text=None, **attrib):
        el = ET.SubElement(parent, f"{{{ATOM_NS}}}{tag}", attrib)
        if text is not None:
            el.text = text
        return el

    add(feed, "id", FEED_ID)
    add(feed, "title", FEED_TITLE)
    add(feed, "subtitle", FEED_SUBTITLE)
    add(feed, "link", href=GALLERY_URL, rel="alternate", type="text/html")
    add(feed, "link", href=GALLERY_URL + FEED_FILENAME, rel="self", type="application/atom+xml")
    add(feed, "updated", format_utc(max(published, default=now)))
    author = add(feed, "author")
    add(author, "name", FEED_TITLE)

    for challenge, when in zip(challenges, published):
        entry = add(feed, "entry")
        add(entry, "id", f"{TAG_PREFIX}{challenge['year']}/w{challenge['weekNumber']:02d}")
        add(entry, "title", entry_title(challenge))
        add(entry, "link", href=week_url(challenge["year"], challenge["weekNumber"]),
            rel="alternate", type="text/html")
        add(entry, "published", format_utc(when))
        add(entry, "updated", format_utc(when))
        add(entry, "summary", entry_summary(challenge))

    ET.indent(feed, space="  ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(feed, encoding="unicode") + "\n"
