"""
scripts/public_urls.py
Única fuente de las direcciones públicas del proyecto: la galería, el repositorio
y el enlace a cada Reto. La usan los scripts que publican fuera de la galería
(Release, feed, bots) para no repetir estas cadenas.
"""

GALLERY_URL = "https://alfocal.github.io/just-relax-and-have-fun/"
REPO_URL = "https://github.com/alfocal/just-relax-and-have-fun"


def week_url(year, week, extra=0):
    """Enlace público al Reto principal o a la pestaña de un Reto extra."""
    base = f"{GALLERY_URL}#/{int(year)}/w{int(week):02d}"
    return f"{base}/extra-{extra}" if extra else base
