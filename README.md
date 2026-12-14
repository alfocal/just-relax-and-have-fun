# 🕹️ Just Relax and Have Fun 🎨

<div align="center">

> *"Dibuja, relájate y disfruta del pixel art cada semana con amigos."*

[![GitHub Pages](https://img.shields.io/badge/🌐_Galería-GitHub_Pages-6366f1?style=for-the-badge)](https://alfocal.github.io/just-relax-and-have-fun/)
[![Pixel Art Size](https://img.shields.io/badge/Lienzo-32x32_px-f43f5e?style=for-the-badge)](PixelArt/README.md)
[![Palettes](https://img.shields.io/badge/Paletas-Lospec_Random-10b981?style=for-the-badge)](https://lospec.com/palette-list/random)
[![License](https://img.shields.io/badge/Comunidad-Amigos_y_PixelArt-fbbf24?style=for-the-badge)](PixelArt/README.md)

[🖼️ Ver Galería Web Online](https://alfocal.github.io/just-relax-and-have-fun/) • [📜 Ver Reglas del Reto](PixelArt/README.md) • [✨ Cómo Participar](#-cómo-participar)

</div>

---

## 👾 ¿Qué es este repositorio?

**Just Relax and Have Fun** es un espacio creado para compartir retos semanales de **Pixel Art** entre amigos y conocidos.

El objetivo principal no es competir, sino tener una excusa divertida y sin presión para dibujar, aprender técnicas de pixel art en baja resolución, explorar paletas de color insospechadas y ver la creatividad de cada autor ante un mismo tema.

---

## 🌟 Reglas Rápidas del Reto

Cada lunes se publica el **Reto principal** en la carpeta [`PixelArt/`](PixelArt/):

```
       ┌────────────────────────────────────────────────────────┐
       │   🎲 TEMA:       del Banco de retos o al azar          │
       │   📏 TAMAÑO:     32 × 32 píxeles                       │
       │   🎨 PALETA:     del Banco de retos o al azar (Lospec) │
       │   📅 FRECUENCIA: Reto semanal                          │
       └────────────────────────────────────────────────────────┘
```

> 📖 **Consulta la normativa completa, la plantilla semanal y consejos de exportación en:**
> 👉 [**PixelArt/README.md (Guía y Reglas Oficiales)**](PixelArt/README.md)

---

## 🎲 Generar Reto extra

Cada semana, incluso una pasada, admite hasta **tres Retos extra compartidos**. En la [galería](https://alfocal.github.io/just-relax-and-have-fun/) pulsa **🎲 Generar Reto extra** y confirma en GitHub la semana y el número que aparecen en la solicitud. El contador indica cuántos hay publicados. El bot te responderá en la issue con el enlace al Reto.

Para pedir el extra 1 necesitas una Obra en el Reto principal de esa semana. Para el 2 necesitas una en el extra 1 y para el 3, una en el extra 2. Cuenta desde que se publica en `main`, también por Pull Request. Puedes solicitarlo aunque no tengas permiso de escritura. Para **participar** en cualquier Reto ya publicado basta con elegir su pestaña.

Si el sorteo o el despliegue falla, edita la misma issue sin cambiar la semana ni el número. Si el Reto ya se guardó, el bot recuperará su enlace. Consulta las [reglas de los Retos extra](PixelArt/README.md#-cómo-pedir-un-reto-extra).

---

## 🚀 Cómo Participar

1. **Elige un Reto** en la [galería](https://alfocal.github.io/just-relax-and-have-fun/). Puedes entrar directamente en cualquier Reto extra publicado, incluso de una semana pasada, sin haber participado en los anteriores.
2. **Crea tu Obra** a **32 × 32 px** con el Tema y la Paleta de esa pestaña. Descarga la Paleta con **⬇️ .pal** e impórtala en tu editor.
3. **Súbela a tu carpeta de Autor** dentro del Reto elegido. Normalmente se llama como tu cuenta de GitHub. Este ejemplo corresponde al Reto principal.

   ```text
   PixelArt/
   └── 2026/
       └── w42/
           └── tu_nombre_de_usuario/
               ├── mi_dibujo.png            <-- PNG reescalado (ej. 256x256 con Nearest Neighbor)
               ├── mi_dibujo.gif            <-- Versión animada (opcional)
               ├── mi_dibujo_timelapse.gif  <-- Timelapse del proceso (opcional)
               └── mi_dibujo.aseprite       <-- Archivo de trabajo editable (opcional)
   ```
   Si Bea empieza por el **Reto extra 1** de esa semana, su Obra va en `PixelArt/2026/w42/_extras/1/bea/`. Puede usar el mismo nombre de archivo en otro Reto. Dentro de un mismo Reto, cada Obra necesita un nombre distinto.

   - **Desde la galería**, pulsa **✏️ Participa** en la pestaña elegida, comprueba el destino, escribe tu carpeta y pulsa **Subir archivos en GitHub**. La galería recuerda tu carpeta. Arrastra los archivos y confirma el commit en `main` si eres colaborador. En otro caso, propón el cambio en una Pull Request.
   - **Por issue**, pulsa **Participar por issue** en la misma hoja. El formulario incluye la semana, el número de extra si corresponde y tu carpeta. Ponle nombre a la Obra y adjunta la imagen. Puedes añadir el Timelapse y tu `.aseprite` comprimido en un `.zip`. El bot publica la Obra y responde con el enlace al Reto. Si algo falla, edita la issue para reintentarlo. Solo para colaboradores, una Obra por issue.
   - **Con una Pull Request**, crea tu carpeta en el Reto elegido y abre una PR con el título `W<semana> - <tu_usuario>`. Puedes ejecutar `python3 scripts/preview.py` para ver cómo quedará la galería con tu Obra. La [guía](PixelArt/README.md) explica las tres vías en detalle.

   En todos los casos se comprueba automáticamente que la galería entienda tus archivos. Tu Obra aparece cuando llega a `main` y termina el despliegue.

---

## 💡 Proponer un Tema o una Paleta

¿Te apetece dibujar algo concreto o has descubierto una paleta preciosa en Lospec? Pulsa **💡 Proponer Tema o Paleta** en la cabecera de la galería para abrir el formulario de GitHub 👉 [**Proponer Tema o Paleta**](https://github.com/alfocal/just-relax-and-have-fun/issues/new?template=proponer-tema-o-paleta.yml). Puede hacerlo cualquiera, aunque no sea colaborador del repositorio.

- **Tema:** una palabra en español.
- **Paleta:** pega su enlace o su slug de [Lospec](https://lospec.com/palette-list) (vale también una paleta tuya, si la publicas allí).
- **Tema y Paleta:** escribe el Tema en **Propuesta** y pega el enlace o el slug en **Paleta para el Tema**. Si se acepta, saldrán juntos en el mismo Reto.
- **Por qué te gusta:** opcional, para convencer a quien la revisa.

Cuando el dueño del repositorio le pone la etiqueta `aceptada`, el bot comprueba que la Paleta existe en Lospec y que ni el Tema ni la Paleta han salido ya en un Reto ni están ya en el **Banco de retos**. Si todo va bien, la añade al Banco, te contesta y cierra la issue; si no, te explica el motivo en la issue. Algún lunes, el sorteo la sacará y el Reto dirá que la propusiste tú.

---

## 🌐 Galería Web en GitHub Pages

Disponemos de un visor interactivo publicado con GitHub Pages donde puedes ver todas las obras expuestas por semana, explorar las paletas de Lospec usadas (con su creador), ver las obras de cada autor, inspeccionarlas ampliadas con renderizado *pixel-perfect* y elegir la apariencia de la página (Oscuro, Claro, Game Boy, Pico-8 o Cyberpunk):

👉 **[Entrar a la Galería de Pixel Art](https://alfocal.github.io/just-relax-and-have-fun/)**

---

## 📁 Estructura del Repositorio

```text
just-relax-and-have-fun/
├── .github/
│   └── ISSUE_TEMPLATE/
│       ├── reto-extra.yml            # Solicitud de un Reto extra
│       ├── participar.yml             # Formulario para participar por issue
│       └── proponer-tema-o-paleta.yml # Formulario para proponer un Tema o una Paleta al Banco de retos
├── .github/workflows/
│   ├── deploy-pages.yml           # Despliegue a GitHub Pages
│   ├── extra-issue.yml            # Publica el Reto extra y responde tras el despliegue
│   ├── participation-issue.yml    # Publica la obra de una issue de participación
│   ├── validate-submissions.yml   # Revisión automática de cada Pull Request y de cada push a main
│   ├── commit-palettes.yml        # Guarda el .pal de los Retos editados a mano
│   ├── aceptar-propuesta.yml      # Añade al Banco de retos la Propuesta con la etiqueta aceptada
│   └── weekly-challenge.yml       # Publica el reto nuevo cada lunes, actualiza la web y crea su Release
├── docs/                      # Archivos de la Galería Web (GitHub Pages)
│   ├── index.html             # Interfaz web retro de la galería
│   ├── style.css              # Estilos pixel art / retro arcade
│   ├── app.js                 # Lógica interactiva y visor modal
│   └── data.json              # Índice generado de retos y obras
├── scripts/
│   ├── build_gallery.py       # Generador del índice de obras y validador de las obras
│   ├── generate_challenge.py  # Generador semanal de challenge.md y la Paleta descargable
│   ├── extra_issue.py         # Comprueba la Obra anterior, sortea y valida el Reto extra
│   ├── participation_issue.py # Coloca y revisa la obra de una issue de participación
│   ├── weekly_release.py      # Título, notas y .pal de la Release de cada semana
│   ├── bank.py                # Banco de retos: lectura, escritura y lo que ya salió en un Reto
│   ├── proposals.py           # Aceptación de Propuestas para el Banco de retos
│   ├── words_es.txt           # Lista local de palabras en español de respaldo
│   └── preview.py             # Previsualización local de la galería, igual que en GitHub Pages
├── banco/
│   └── retos.json             # Banco de retos: Temas y Paletas propuestos (empieza vacío)
├── PixelArt/
│   ├── README.md              # Reglas oficiales y guía paso a paso
│   └── 2026/
│       └── w42/
│           ├── challenge.md   # Información del reto (tema y paleta Lospec)
│           ├── resurrect-64.pal # Paleta descargable, generada desde challenge.md
│           └── sgarcia/       # Una carpeta por autor (usuario de GitHub)
│               ├── rest.png
│               └── rest.aseprite
├── .gitignore
├── AGENTS.md                  # Guía del proyecto para agentes de código
├── CLAUDE.md                  # Importa AGENTS.md para Claude Code
└── README.md
```

---

## 🧰 Herramientas Recomendadas

- **Editores de Pixel Art:**
  - [Aseprite](https://www.aseprite.org/)
  - [Pixquare](https://www.pixquare.art)
  - [Lospec Pixel Art Tool](https://lospec.com/pixel-art-maker)
- **Recursos de Paletas:**
  - [Lospec Random Palette](https://lospec.com/palette-list/random)
  - [Lospec Palette List](https://lospec.com/palette-list)

---

<div align="center">
  <sub>Hecho con 🩵, píxeles y ganas de pasar un buen rato.</sub>
</div>
