# just-relax-and-have-fun

Retos semanales de pixel art entre amigos (32×32 px, tema aleatorio, paleta de Lospec) con una galería web estática en GitHub Pages.

Todo el contenido visible (README, reglas, textos de la web, mensajes del script, comentarios) está en **español**. Mantenlo así.

## Vocabulario

[`GLOSSARY.md`](GLOSSARY.md) fija los términos del proyecto (**Reto**, **Tema**, **Paleta**, **Creador de la Paleta**, **Obra**, **Timelapse**, **Autor**, **Banco de retos**, **Propuesta**, **Aviso semanal**, **Apariencia**). Úsalos en el código, la web, la documentación y los mensajes, y evita los sinónimos que desaconseja. En especial:

- **Apariencia** es el estilo visual de la galería (Oscuro, Claro, Game Boy...); **Tema** es solo la palabra del **Reto**. No llames «tema» a una **Apariencia** (ni `theme` en el código, salvo el estándar `<meta name="theme-color">`).
- **Creador de la Paleta** es quien la publicó en Lospec; **Autor** es solo quien envía **Obras**.

## Cómo funciona

```
PixelArt/<año>/w<semana>/challenge.md            → metadatos del reto
PixelArt/<año>/w<semana>/<usuario>/*.png|.aseprite → obras de cada autor
        │
        ▼  scripts/build_gallery.py
docs/data.json + docs/feed.xml (generados, en .gitignore: no se commitean)
        │
        ▼  docs/index.html + docs/app.js (JS vanilla, sin build)
GitHub Pages (.github/workflows/deploy-pages.yml en cada push a main)
```

El despliegue copia `docs/*` y `PixelArt/` a `_site/`, así que en producción las rutas de imagen (`PixelArt/...`) son relativas a la raíz del sitio. Las imágenes no se duplican.

Feed de los Retos (parte del **Aviso semanal**): `scripts/feed.py` escribe `docs/feed.xml`, un Atom 1.0 que el constructor genera junto a `data.json` y que el despliegue publica en la raíz del sitio (`feed.xml`). Lleva una entrada por **Reto** (solo las semanas con `challenge.md`; nunca una por **Obra**), los últimos 52 de más nuevo a más antiguo. Cada entrada tiene por título «Semana N (AAAA) — <Tema>» (como la Release), un resumen en texto con el **Tema**, la **Paleta** (colores y **Creador de la Paleta**) y las fechas, y enlaza a la URL pública de su semana (`week_url()`). Su fecha (`published` = `updated`) es la llegada en Git de su `challenge.md` (`git_arrivals()`, por eso también necesita el historial completo) o, si no consta, el lunes de su semana a las 07:13 UTC, la hora del cron. Los identificadores son `tag:alfocal.github.io,2026:just-relax-and-have-fun:<año>/w<semana>` (y `…:feed` el del feed): no los cambies, o los lectores repetirán las entradas. El `<updated>` del feed es el de su entrada más reciente. `docs/index.html` lo declara con `<link rel="alternate">` y lo enlaza en la cabecera (`📡 Feed`).

Cada semana tiene su dirección en la galería, la ruta hash `#/<año>/w<semana>` (p. ej. `#/2026/w50`): abre la galería filtrada en ese Reto. Es la URL pública de un Reto, a la que apuntan la Release, el feed y los bots. `docs/app.js` mantiene sincronizados el filtro de semanas y la dirección (`applyWeekRoute()`, `urlForWeek()`): elegir una semana añade una entrada al historial (atrás y adelante las recorren), «Todas las semanas» deja la dirección sin ruta, y una ruta mal formada o a una semana que no existe muestra todas las semanas y se quita de la dirección. Las direcciones son relativas a la página, así que funcionan en `preview.py` y bajo `/just-relax-and-have-fun/`. En Python, la URL de la galería, la del repositorio y el enlace a una semana (`week_url(año, semana)`) salen solo de `scripts/public_urls.py`: no repitas esas cadenas en otros scripts.

Cada Pull Request y cada push a `main` ejecutan `.github/workflows/validate-submissions.yml`, que lanza el script con `--strict` y falla si hay errores (en GitHub Actions los problemas salen como anotaciones en los archivos). El push cuenta porque los colaboradores suben sus **Obras** directamente a `main` desde la hoja de participación de la web: el botón «Participa» de cada semana pide la carpeta del **Autor** (la guarda en `localStorage`, clave `just-relax-and-have-fun:carpeta`) y abre la página de subida de GitHub en `main/PixelArt/<año>/w<semana>/<carpeta>` (`uploadUrl()` en `docs/app.js`; GitHub admite así una carpeta que aún no existe).

Cada lunes a las 07:13 UTC, `.github/workflows/weekly-challenge.yml` ejecuta `scripts/generate_challenge.py` para crear `PixelArt/<año>/w<semana>/challenge.md` (dos dígitos, `w01`..`w53`) y su `palette.pal` (palabra aleatoria en español desde la API pública con respaldo en `scripts/words_es.txt`, más paleta aleatoria de Lospec evitando repetir las usadas), valida con `build_gallery.py --strict`, sube el commit a `main` como `github-actions[bot]` y llama a `.github/workflows/deploy-pages.yml` mediante `workflow_call` con el SHA recién subido (un push con `GITHUB_TOKEN` no dispara `on: push`). Si la semana ya existe, no modifica el Reto. También admite `workflow_dispatch` con fecha, tema o paleta opcionales.

Después del despliegue, el job `release` publica la GitHub Release de la semana, la parte del **Aviso semanal** que llega a quien sigue el repositorio: etiqueta `2026-w51`, título «Semana 51 (2026) — <Tema>», notas con fechas, Tema, lienzo, Paleta (enlace a Lospec, número de colores, HEX y Creador de la Paleta) y enlace a la semana (`week_url`), y el `palette.pal` adjunto con el nombre de descarga de la galería (`palette_download_name()` en `build_gallery.py`). Todo eso sale de `scripts/weekly_release.py` (`release_for_challenge(ruta del challenge.md)` → `WeeklyRelease` con `tag`, `title`, `notes` y `asset_name`), a partir del `challenge.md`, así que también sirve para semanas ya publicadas; el generador lo deja en `GITHUB_OUTPUT` (`release_tag`, `release_title`, `release_notes` multilínea con delimitador, `release_asset`) incluso cuando la semana ya existía. La Release apunta al commit del Reto (el recién subido o, si ya existía, el que añadió su `challenge.md`). Si el Reto existe pero falta su Release, volver a lanzar el workflow la crea; si ya están los dos, no hace nada. Al cambiar el formato de `challenge.md`, comprueba que las notas siguen saliendo bien.

Releases de las semanas pasadas: `scripts/past_releases.py` (de un solo uso, se lanza a mano con `gh` con sesión iniciada) crea las que faltan con ese mismo `weekly_release.py`. Para cada semana con `challenge.md` sin Release, de la más antigua a la más nueva, pone la etiqueta en el commit que añadió su `challenge.md` (`git log --diff-filter=A`) y adjunta el `.pal`; solo la semana más nueva queda como latest (`--latest`; las demás, `--latest=false`, así que si el Reto en curso ya tiene Release, la conserva). La decisión es pura (`plan_past_releases()`, probada con dobles de Git y de la lista de Releases) y la llamada a `gh` es fina. `--dry-run` imprime el plan sin crear nada; volver a ejecutarlo no hace nada. GitHub les pone la fecha del día en que se crean, y quien sigue el repositorio recibe un aviso por cada una.

## Comandos

```bash
python3 scripts/build_gallery.py            # genera docs/data.json y docs/feed.xml, y lista avisos/errores
python3 scripts/build_gallery.py --strict   # igual, pero sale con código 1 si hay errores (lo que corre en las PR)
python3 scripts/generate_challenge.py --dry-run  # prueba la generación semanal sin escribir archivos
python3 scripts/past_releases.py --dry-run  # lista las Releases de semanas pasadas que se crearían, sin crear nada
python3 -m unittest discover -s tests       # pruebas de generate_challenge.py, build_gallery.py (y su feed), public_urls.py y past_releases.py

# Previsualizar en http://localhost:8000/ (si el puerto está ocupado, usa el siguiente libre)
python3 scripts/preview.py                   # abre el navegador; --sin-navegador para no abrirlo
python3 scripts/preview.py --movil           # escucha en toda la red local para probar en el móvil
```

`preview.py` reproduce la estructura de GitHub Pages sin copiar nada (`docs/*` en la raíz, `PixelArt/` al lado), regenera `data.json` y `feed.xml` en cada carga de la página (la web pide `data.json` con `?v=`) y al pedir el feed, muestra los errores de validación cuando cambian y desactiva la caché. Si se sirve la raíz del repo con `python3 -m http.server`, la galería está en `/docs/`: la web pide las imágenes en `PixelArt/...` y, si fallan, en `../PixelArt/...`.

Para validar cambios, ejecuta `python3 -m unittest discover -s tests`, `python3 scripts/build_gallery.py --strict`, revisa `docs/data.json` y `docs/feed.xml` y abre la galería.

## Convenciones

- Python solo con librería estándar; JS/CSS sin dependencias ni bundler. No añadas dependencias sin motivo.
- Apariencias de la web: variables CSS bajo `[data-appearance="..."]` en `docs/style.css` + `<option>` en el selector `#appearance-select` de `docs/index.html`. Un script en el `<head>` de `index.html` aplica la guardada en `localStorage` (`pixelart_appearance`) antes de pintar y migra la clave antigua `pixelart_theme`. `app.js` copia el `--bg-dark` de la Apariencia en `<meta name="theme-color">` (barra del navegador en el móvil y ventana de la PWA).
- Favicon e iconos de la PWA (`docs/manifest.webmanifest`): todos salen del mismo pixel art de 32×32 (`favicon.svg`), escalado a múltiplos enteros sin suavizado: `favicon.png` ×16 (512 px), `icon-192.png` ×6. `apple-touch-icon.png` (180 px) e `icon-maskable.png` (512 px) llevan fondo opaco `#181b2a` (iOS pinta de negro lo transparente); en la maskable el dibujo cabe en el círculo central del 80 %. Las rutas son relativas porque la web vive en `/just-relax-and-have-fun/`.

## Commits y Pull Requests

- **Sin atribución a agentes**: no añadas `Co-Authored-By:` de un agente, `Claude-Session:`, "Generated with Claude Code" ni nada parecido de ningún agente (Claude, Codex, Antigravity…) en commits, descripciones de PR o comentarios. En Claude Code, `.claude/settings.json` lo desactiva (`attribution`), pero esta regla manda aunque el entorno pida lo contrario.
- **Ningún agente es autor**: los commits no pueden ir a nombre de un agente (p. ej. `Claude <noreply@anthropic.com>`). Antes de commitear, comprueba `git config user.name` / `user.email`; si es un agente o no está configurado, pregunta a nombre de quién deben ir.

## Supuestos del script (tenlos en cuenta al tocar contenido o código)

- `challenge.md` se parsea línea a línea: el primer `#` es el título; las líneas cuya clave (lo que va antes de `:`, solo letras) **empieza** por `tema`, `fecha` o `paleta` rellenan esos campos (la paleta toma el primer enlace markdown). `Creador de la paleta` (o `Autor de la paleta`, la forma antigua que conservan los `challenge.md` pasados, que no se reescriben) es el **Creador de la Paleta**: en `data.json`, `palette.creator` (`null` si no consta), y la galería lo muestra junto a la **Paleta**. Los colores son los `` `#rgb` ``/`` `#rrggbb` `` escritos **entre comillas invertidas**. Si cambias la plantilla de `PixelArt/README.md`, comprueba que el parser la sigue entendiendo.
- Paleta descargable: `sync_palette_file()` crea o actualiza `PixelArt/<año>/w<semana>/palette.pal` (JASC-PAL con CRLF, igual que el `.pal` de Lospec) a partir de los colores de `challenge.md`, así que no se edita a mano. Está en el repositorio: al llegar a `main` un `challenge.md` nuevo o cambiado, `.github/workflows/commit-palettes.yml` ejecuta el script y commitea el `.pal` como `github-actions[bot]` (ese commit no vuelve a lanzar workflows, y no hace falta: el despliegue ya lo genera por su cuenta). Si falta o no coincide, el script lo reescribe y da un aviso, no un error. En `data.json` es `palette.file` (`path` y `filename`, el nombre con el que se descarga: `resurrect-64.pal`); sin colores, `null` y la web no muestra el botón `⬇️ .pal`.
- Cada subcarpeta de la semana es un **Autor** (nombre de usuario de GitHub). Solo se leen los archivos directamente dentro (las subcarpetas dan error). Se ignoran las carpetas duplicadas por el explorador (`alfocal copia`, `alfocal copy 2`).
- Un **Autor** puede subir varias **Obras**. Los archivos se agrupan por nombre sin extensión ni sufijo de tamaño (`_32x32`, `_8x`, `@8x`, `_x8`, `_large`, `_grande`, `_big`, `_small`, `_original`): cada grupo es una **Obra** en `data.json` (`artworks[]` con `image` = la versión estática más grande, o el GIF si no hay otra; `animation` = el GIF animado más grande si hay también estática, si no `null`; `timelapse`; `variants` y `sources`). Las imágenes con `timelapse` (o `time-lapse`) en el nombre (`gato_timelapse.gif`) son el timelapse del proceso: no compiten por `image`/`animation` y, como los archivos fuente, van con la imagen del mismo nombre; si el autor solo tiene un diseño, van con ese aunque el nombre no coincida (si hay varios timelapses, el más grande y el resto a `variants`).
- Orden: `git_arrivals()` saca del historial de git cuándo llegó cada archivo (fecha del commit que lo añadió, siguiendo renombrados). Cada obra lleva `arrivedAt` (su archivo más antiguo; la más antigua de cada autor, el primer archivo que hubo en su carpeta, aunque luego se borrara) y `docs/app.js` las ordena una a una por esa fecha, aunque sean del mismo autor. Lo que aún no está commiteado llega "ahora", así que va al final; a igualdad de fecha o sin historial, por nombre de autor y de archivo. Por eso `deploy-pages.yml` hace el checkout con `fetch-depth: 0`: en un clon superficial todo parece llegar a la vez.
- Errores de validación (solo lo que impide que la galería muestre algo): archivo fuente o timelapse sin imagen, subcarpetas, carpeta de autor sin imágenes. El tamaño y las proporciones de las imágenes **no** se validan a propósito: las normas son flexibles y se suelen subir escaladas (6x, 8x...).
- GIF animados: `gif_frame_count()` recorre los bloques del GIF (sin dependencias) y, si hay más de un fotograma, la imagen lleva `"animated": true`. La web nunca arranca animada: muestra la estática (si solo hay GIF, su primer fotograma dibujado en un canvas, `firstFrameUrl()`) y los botones `▶ GIF` / `▶ TIMELAPSE` de la tarjeta, o `Ver:` en el visor, cambian de vista (`'still'`, `'animation'`, `'timelapse'`; ver `viewFile()` y `MOVING_VIEWS`); el visor se abre como estuviera la tarjeta. En las tarjetas, las imágenes pequeñas (PNG o GIF) se amplían a un múltiplo entero de su tamaño hasta unos 192 px (`CARD_IMAGE_SIZE` en `docs/app.js`), calculado con la versión más pequeña para que todas las vistas se vean igual de grandes.
- El zoom del visor toma 32 px como base (8x = 256 px) y solo fija el ancho: si no cabe (p. ej. 16x en móvil) se reduce al hueco disponible; las imágenes no cuadradas se ajustan sin deformarse (`object-fit: contain`). El visor nunca supera el alto de la pantalla: su contenido se desplaza y el botón de cerrar queda fijo. Las rutas se codifican en `assetUrl()` (`docs/app.js`), así que los nombres con espacios o `#` funcionan.
