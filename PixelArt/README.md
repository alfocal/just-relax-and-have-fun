# 🎨 Reglas de los Retos Semanales de Pixel Art

¡Bienvenido/a al rincón de pixel art de **Just Relax and Have Fun**! 👾
Aquí nos reunimos cada semana para practicar, experimentar y sobre todo pasarlo bien dibujando en baja resolución. No importa tu nivel: el objetivo es relajarse, aprender y compartir.

---

## 📜 Reglas Generales del Reto

Cada semana se publica un **Reto principal** con estas reglas.

| Parámetro | Regla |
| :--- | :--- |
| **📏 Tamaño del lienzo** | Exactamente **32 × 32 píxeles** (¡la magia de la baja resolución!). |
| **🎲 Tema** | **Una palabra** que sale **del Banco de retos o al azar**, como tema central del reto. |
| **🎨 Paleta de color** | **Una paleta de [Lospec](https://lospec.com/palette-list)** que sale **del Banco de retos o al azar** ([Lospec Random Palette](https://lospec.com/palette-list/random)). *(Solo se pueden usar los colores de dicha paleta)*. |
| **📅 Frecuencia** | Reto semanal (renovado cada semana). |

---

## 🎲 Cómo pedir un Reto extra

Puedes retomar cualquier semana publicada. Hay **tres Retos extra como máximo por semana**, compartidos entre todos. Cada uno conserva las fechas de la semana y el lienzo de 32 × 32 píxeles. Su Tema y su Paleta se sortean al azar sin repetir los de otros Retos. El Banco de retos y el Aviso semanal se reservan al Reto principal.

1. Abre esa semana en la [galería](https://alfocal.github.io/just-relax-and-have-fun/) y busca **🎲 Generar Reto extra** al pie del Reto. El contador indica cuántos extras hay publicados. Con tres verás **✅ Todos los Retos generados**.
2. Comprueba que tienes una Obra publicada en el Reto que indica la galería. Cuenta cualquiera de las tres vías de entrega cuando la Obra llegue a `main`. Una Pull Request pendiente todavía no cuenta.
3. Pulsa el botón y confirma la solicitud en GitHub. El formulario ya lleva la semana y el número del siguiente extra, independientemente de la pestaña que tengas abierta. El bot comprueba la cuenta que abre la issue y su carpeta de Autor, aunque la cuenta carezca de permiso de escritura. La carpeta `sgarcia`, por ejemplo, corresponde a `sergiga`.
4. El bot registra en un comentario la semana y el número de extra. Tras el despliegue responde en la issue con el enlace a la pestaña del Reto extra. Si dos personas piden el mismo extra a la vez, ambas reciben el mismo enlace. La ficha conserva la primera solicitud publicada.

| Para pedir | Publica una Obra en |
| --- | --- |
| Extra 1 | El Reto principal de esa semana |
| Extra 2 | El extra 1 de esa semana |
| Extra 3 | El extra 2 de esa semana |

Por ejemplo, Ana publica una Obra en el principal y pide el extra 1. Bea puede participar directamente en ese extra y pedir el 2. Para pedir el 3, cualquiera de las dos tendrá que publicar una Obra en el 2. Una sola persona también puede pedir los tres en orden.

Si el bot indica que falta una Obra, publícala y edita la issue. Si falla el sorteo o el despliegue, edita igualmente la misma issue **sin cambiar la semana ni el número**. Un sorteo fallido deja libre la plaza. Si el Reto ya se guardó, se vuelve a desplegar sin repetir el sorteo.

---

## 🛠️ Cómo Generar el Reto de una Nueva Semana

Cada lunes por la mañana (a las 07:15 en Madrid) el repositorio publica automáticamente el reto de la semana mediante GitHub Actions (`.github/workflows/weekly-challenge.yml`): elige el Tema y la Paleta **del Banco de retos o al azar** (las Propuestas conjuntas salen en el mismo Reto), crea `PixelArt/<AÑO>/w<Nº_SEMANA>/challenge.md` junto al `.pal` con el nombre de descarga de la Paleta y actualiza la galería web. Después publica la **Release** de la semana en GitHub (`2026-w51`, «Semana 51 (2026) — Tema»), parte del **Aviso semanal**: lleva las fechas, el Tema, la Paleta con sus colores y su Creador, quién propuso el Tema o la Paleta si salieron del Banco, el enlace a la semana en la galería y el `.pal` adjunto para importarlo en tu editor. Para recibirla, pulsa **Watch → Custom → Releases** en el repositorio. También puede lanzarse a mano desde la pestaña **Actions** (*Publicar reto semanal*) o en local con `python3 scripts/generate_challenge.py`.

El **Banco de retos** está en [`banco/retos.json`](../banco/retos.json): dos listas, `temas` (`{"tema": "Brújula", "propuesto_por": "usuario", "issue": 12}`) y `paletas` (`{"paleta": "slug-de-lospec", "propuesto_por": "usuario", "issue": 13}`). Una entrada de `temas` puede llevar también `paleta` con el slug de Lospec para sortearlos juntos. Cuando un Reto usa una de sus Propuestas, su ficha, la galería, la Release y el feed dicen «propuesto por @usuario» (el Tema) o «propuesta por @usuario» (la Paleta). Lo que ya salió no se borra del Banco: el sorteo lo reconoce en los `challenge.md` publicados y no lo repite. El Tema o la Paleta que se fuercen al lanzar el workflow a mano mandan sobre el Banco.

### 💡 Proponer un Tema o una Paleta para el Banco

Cualquiera puede proponer, aunque no sea colaborador del repositorio:

1. Pulsa **💡 Proponer Tema o Paleta** en la cabecera de la galería o abre el formulario [**Proponer Tema o Paleta**](https://github.com/alfocal/just-relax-and-have-fun/issues/new?template=proponer-tema-o-paleta.yml).
2. Elige el **Tipo** (Tema, Paleta o Tema y Paleta) y escribe la **Propuesta**: el Tema (una palabra en español), o el enlace o el slug de la Paleta en [Lospec](https://lospec.com/palette-list) (lo que va después de `palette-list/`; si quieres proponer una paleta tuya, publícala antes allí). Para proponer ambos juntos, escribe el Tema en **Propuesta** y el enlace o slug en **Paleta para el Tema**. Si quieres, cuenta **por qué te gusta**.
3. El dueño del repositorio la revisa y, si le gusta, le pone la etiqueta `aceptada`. Entonces el bot (`.github/workflows/aceptar-propuesta.yml`) comprueba que la Paleta existe en Lospec y que ni el Tema ni la Paleta han salido ya en un Reto ni están en el Banco:
   - Si todo va bien, la añade a `banco/retos.json` con tu usuario y el número de la issue, te contesta y cierra la issue.
   - Si no, te explica el motivo en la issue y quita la etiqueta. Puedes editar la issue y pedir que vuelvan a ponerla, o abrir otra Propuesta.

La etiqueta `aceptada` solo cuenta si la pone alguien con permiso de escritura en el repositorio.

Si prefieres prepararlo manualmente, sigue estos pasos:

1. **Obtener el tema aleatorio**:
   - Genera una palabra al azar usando cualquier generador (por ejemplo [PalabrasAleatorias](https://palabrasaleatorias.com/) o similar).
2. **Obtener la paleta de colores**:
   - Entra en [https://lospec.com/palette-list/random](https://lospec.com/palette-list/random) y anota el nombre de la paleta, su creador (quien la publicó en Lospec), su URL y los códigos HEX de los colores.
3. **Crear la carpeta y el archivo de la semana**:
   - Estructura de carpetas: `PixelArt/<AÑO>/w<Nº_SEMANA>/`
     *Ejemplo:* `PixelArt/2026/w42/`
   - Dentro de esa carpeta, crea el archivo `challenge.md` usando la plantilla a continuación.
   - No hace falta nada más: al llegar a `main`, se genera el archivo a partir de los colores de `challenge.md`. Su nombre sale del de la Paleta (por ejemplo, *N (L) ES* se guarda como `n-l-es.pal`). Si cambias de Paleta, el archivo nuevo sustituye al anterior. Ese mismo archivo se descarga desde la galería con el botón **⬇️ .pal** y se adjunta a la Release semanal.

### 📋 Plantilla para `challenge.md`

Copia y pega este contenido en el `challenge.md` de la semana correspondiente:

```markdown
# 🏆 Reto Pixel Art - Semana [Nº] ([Año])

- **📅 Fechas:** [Fecha Inicio] - [Fecha Fin]
- **💡 Tema:** **[PALABRA_ALEATORIA]**
  - Propuesto por @[usuario]  ← solo si el Tema sale del Banco de retos
- **📏 Tamaño:** 32 × 32 píxeles
- **🎨 Paleta:** [[Nombre de la Paleta]](https://lospec.com/palette-list/[slug-paleta]) ([Nº] colores)
  - Propuesta por @[usuario]  ← solo si la Paleta sale del Banco de retos
  - Creador de la paleta: [Nombre del creador en Lospec]
  - Colores (HEX): `#HEX1`, `#HEX2`, `#HEX3`, `#HEX4`...

---

## 🎨 Muestra de Paleta
<!-- Puedes incluir los cuadritos de color si lo deseas -->
| Color | Código HEX |
| :--- | :--- |
| Color 1 | `#000000` |
| Color 2 | `#ffffff` |

---

## 👥 Participaciones
Las obras de los participantes se irán enlazando aquí conforme se añadan mediante Pull Request:

- [@usuario1](usuario1/): [Título o descripción opcional]
- [@usuario2](usuario2/): [Título o descripción opcional]
```

---

## 🚀 Cómo Participar y Subir tu Obra

Elige una semana y abre la pestaña del Reto que te apetezca. Puedes participar directamente en cualquier Reto extra publicado aunque te hayas saltado los anteriores. Usa el Tema y la Paleta de esa pestaña.

### 1. Prepara tu carpeta personal
Tu carpeta de Autor suele llamarse como tu usuario de GitHub. El nombre `_extras` está reservado. La ubicación depende del Reto elegido.

- Para el **Reto principal**, crea tu carpeta en `PixelArt/<AÑO>/w<SEMANA>/`.
- Para un **Reto extra**, créala en `PixelArt/<AÑO>/w<SEMANA>/_extras/<NÚMERO>/`. Por ejemplo, Bea puede empezar directamente en el extra 2 de la semana 42 con `PixelArt/2026/w42/_extras/2/bea/gato.png`.

Si subes la Obra desde la galería, GitHub crea la carpeta por ti (ver el [paso 5](#5-envía-tu-obra)). Así quedaría una entrega en el Reto principal.

```text
PixelArt/
└── 2026/
    └── w42/
        ├── challenge.md
        ├── resurrect-64.pal     <-- Paleta del Reto principal
        └── tu_usuario/          <-- Tu carpeta
            ├── dibujo.png       <-- Tu imagen PNG (agrandada)
            └── dibujo.aseprite  <-- Archivo fuente (opcional)
```

### 2. Formato de los archivos
- **🖼️ Imagen PNG (Recomendado/Obligatorio):**
  - Guarda tu obra en formato `.png`.
  - **Agrandado / Reescalado:** Como 32×32 píxeles se ve diminuto en pantallas modernas, exporta una versión escalada a **4x (128×128)**, **8x (256×256)** o **16x (512×512)**.
  - ⚠️ **Muy Importante:** Al reescalar o exportar, usa el filtro de interpolación **Vecino más próximo (*Nearest Neighbor* / Por aproximación)** para que los píxeles se mantengan 100% nítidos y no se vean borrosos.
  - Si quieres, también puedes incluir la versión a 32×32 original (ej. `dibujo_32x32.png` y `dibujo_large.png`). Los archivos con el mismo nombre y un sufijo de tamaño (`_32x32`, `_8x`, `@8x`, `_large`, `_grande`...) se muestran como una sola obra.
- **🎞️ GIF animado (Opcional):**
  - ¿Te animas a darle movimiento? Sube tu obra como `.gif` animado, con los mismos colores de la paleta. En la galería se ve quieta y se reproduce al pulsar el botón **▶ GIF**.
  - Puedes exportarlo a 32×32 o escalado (en Aseprite: *Archivo → Exportar como…* con formato `.gif` y el escalado que quieras); los GIF pequeños se amplían en la galería sin perder nitidez.
  - Si subes la versión estática y la animada con el mismo nombre (`dibujo.png` + `dibujo.gif`), se muestran como una sola obra: se ve la estática y **▶ GIF** cambia a la animada. Si solo subes el GIF, se ve su primer fotograma.
- **⏱️ Timelapse (Opcional):**
  - ¿Quieres enseñar cómo lo has dibujado? Sube el timelapse del proceso como `.gif` con el mismo nombre que tu imagen y el sufijo `_timelapse` (`dibujo.png` + `dibujo_timelapse.gif`). Es independiente del GIF animado: puedes subir uno, otro o los dos.
  - En la galería aparece el botón **▶ TIMELAPSE** para verlo.
- **💾 Fichero fuente (Opcional):**
  - Si quieres compartir tu proceso o capas, añade el archivo de origen de tu programa: `.aseprite`, `.psd`, `.kra`, etc.
  - Ponle el mismo nombre que a su imagen (`dibujo.png` + `dibujo.aseprite`) para que la galería sepa a qué obra pertenece.

### 3. ¿Más de una Obra en el mismo Reto?
Puedes reutilizar un nombre en distintos Retos. Dentro de un mismo Reto, pon las Obras directamente en tu carpeta, cada una con su propio nombre.

```text
tu_usuario/
├── gato.png
├── gato.aseprite
├── perro.png
└── perro.aseprite
```

### 4. Compruébalo en local (opcional)
Si trabajas con una copia del repositorio en tu ordenador, antes de enviarla puedes ver cómo quedará la galería con tu obra. Solo necesitas Python 3; desde la carpeta del repositorio:

```bash
python3 scripts/preview.py
```

Se abre la galería en tu navegador (`http://localhost:8000/`), igual que la web publicada. En la terminal verás si la revisión automática va a encontrar algún problema con tus archivos. Si cambias algo en tu carpeta, recarga la página. Para salir, pulsa `Ctrl+C`.

¿Quieres verlo en el móvil? Usa `python3 scripts/preview.py --movil` y abre en el móvil la dirección que aparece (tienen que estar en la misma wifi).

### 5. Envía tu obra
Hay tres vías. En todas se revisa automáticamente que la galería entienda tus archivos (por ejemplo, que cada archivo fuente tenga su imagen).

**A. Desde la galería, con la página de subida de GitHub (sin Git)**
1. En la [galería](https://alfocal.github.io/just-relax-and-have-fun/), abre la pestaña del Reto y pulsa **✏️ Participa**. Comprueba la semana y el Reto que indica la hoja.
2. Escribe tu carpeta de autor: normalmente tu usuario de GitHub (por ejemplo, `sgarcia` para sergiga). La galería la recuerda en tu navegador para la próxima vez.
3. Pulsa **⬆️ Subir archivos en GitHub**. Se abre la página de subida del repositorio en tu carpeta del Reto elegido, aunque la carpeta aún no exista.
4. Arrastra tu imagen, tu `.aseprite` y tu timelapse, con los nombres que se explican arriba.
5. Si eres colaborador del repositorio, deja marcado *Commit directly to the `main` branch* y confirma: tu obra aparecerá en la galería en cuanto se despliegue. Si no lo eres, GitHub te ofrecerá proponer el cambio en una Pull Request.

Cada subida a `main` pasa la misma revisión que las Pull Requests. Si algo falla, el dueño del repositorio se entera y te ayudará a arreglarlo.

**B. Por issue, con los archivos adjuntos (cómodo desde el móvil o el iPad)**

Solo para colaboradores del repositorio. Una obra por issue: si tienes dos, abre dos.

1. En la [galería](https://alfocal.github.io/just-relax-and-have-fun/), pulsa **✏️ Participa** en la pestaña elegida, escribe tu carpeta y pulsa **📱 Participar por issue**. Se abre el formulario [*Participar con una Obra*](https://github.com/alfocal/just-relax-and-have-fun/issues/new?template=participar.yml) con la semana, el número de extra si corresponde y tu carpeta.
   - El campo **Reto extra** vacío indica el principal. Para un extra, escribe 1, 2 o 3.
   - Si lo abres desde GitHub, la **semana** vacía es la actual (en España) y la **carpeta** vacía es tu usuario de GitHub en minúsculas. Para entregar tarde, escribe la semana del reto (`2026/w42`).
2. Escribe el **nombre de tu obra** (por ejemplo, `gato`): así se llamarán tus archivos, aunque los adjuntos lleguen con otro nombre.
3. Adjunta la **imagen** arrastrándola al campo (o con el botón de adjuntar en el móvil). Si también tienes la versión animada, añade su GIF en el mismo campo.
4. Opcional: adjunta el **timelapse** (GIF) y tu **archivo fuente** comprimido en un `.zip` con un único archivo dentro (GitHub no admite `.aseprite` como adjunto; el bot lo descomprime).
5. Envía la issue. Un bot coloca los archivos en tu carpeta (`gato.png`, `gato-timelapse.gif`, `gato.aseprite`), los revisa y los sube a `main`. Cuando termina, cierra la issue con el enlace a la pestaña del Reto, donde tu obra aparece en unos minutos.
6. Si algo falla (una semana sin reto, un adjunto que no es una imagen, ya tienes una obra con ese nombre...), el bot te explica en la issue qué pasa y la deja abierta. Edita la issue para corregirlo y lo vuelve a intentar.

Si no eres colaborador, el bot te explicará que pidas acceso o abras una Pull Request, y cerrará la issue.

**C. Con una Pull Request**
1. Crea una nueva rama en git (ej. `git checkout -b w42-tu-usuario`).
2. Añade tu carpeta con tus archivos en el Reto elegido, según el paso 1.
3. Haz push a tu fork o al repositorio.
4. Abre una **Pull Request** con un título descriptivo (ej: `W42 - Obra de tu_usuario`).
5. Si la revisión automática encuentra algún problema, verás el motivo en la propia PR.
6. Tu Obra aparecerá en su pestaña cuando la PR se integre en `main` y termine el despliegue.

---

## 🧰 Herramientas Recomendadas

- **Editores de Pixel Art:**
  - [Aseprite](https://www.aseprite.org/)
  - [Pixquare](https://www.pixquare.art)
  - [Lospec Pixel Art Tool](https://lospec.com/pixel-art-maker)

---

¡Disfruta, experimenta y diviértete creando! 🌟
