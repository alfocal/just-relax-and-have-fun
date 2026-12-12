"""
scripts/public_urls.py
Única fuente de las direcciones públicas del proyecto: la galería, el repositorio
y el enlace a cada Reto. La usan los scripts que publican fuera de la galería
(Release, feed, bots) para no repetir estas cadenas.
"""

GALLERY_URL = "https://alfocal.github.io/just-relax-and-have-fun/"
REPO_URL = "https://github.com/alfocal/just-relax-and-have-fun"


def week_url(year, week):
    """Enlace público a la semana de un Reto en la galería: `#/<año>/w<semana>`."""
    return f"{GALLERY_URL}#/{int(year)}/w{int(week):02d}"
