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

Cada semana tenemos un nuevo reto publicado en la carpeta [`PixelArt/`](PixelArt/):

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

## 🚀 Cómo Participar

1. **Revisa el reto semanal:** Consulta la [Galería Web](https://alfocal.github.io/just-relax-and-have-fun/) o lee el `challenge.md` de la carpeta `PixelArt/<año>/w<semana>/`.
2. **Crea tu obra:** Dibuja a **32x32 px** usando únicamente los colores de la paleta indicada. Puedes descargarla desde la galería (**⬇️ .pal**) e importarla en tu editor.
3. **Súbela.** Tus archivos van en tu carpeta de autor (normalmente, tu usuario de GitHub) dentro de la semana:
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
   ¿Más de un diseño esa semana? Ponlos todos en tu carpeta, cada uno con su nombre y su archivo fuente con el mismo nombre (`gato.png` + `gato.aseprite`, `perro.png` + `perro.aseprite`).

   Hay tres formas de subirlos:
   - **Desde la galería (sin Git):** pulsa **✏️ Participa** en la semana del reto, escribe tu carpeta (la galería la recuerda en tu navegador) y pulsa **Subir archivos en GitHub**. Se abre la página de subida de GitHub ya en tu carpeta, aunque aún no exista: arrastra la imagen, el `.aseprite` y el timelapse, y confirma el commit en `main`. Si no eres colaborador del repositorio, GitHub te ofrecerá proponer el cambio en una Pull Request.
   - **Por issue (cómodo desde el móvil o el iPad):** en la misma hoja de **✏️ Participa**, pulsa **Participar por issue**. Se abre un formulario con la semana y tu carpeta ya rellenas: ponle nombre a tu obra, adjunta la imagen y, si quieres, el timelapse y tu `.aseprite` comprimido en un `.zip` (GitHub no admite `.aseprite` como adjunto). Un bot la coloca en tu carpeta, la revisa, la publica y cierra la issue con el enlace a la semana; si algo falla, te lo explica en la issue y basta con editarla para reintentarlo. Una obra por issue, y solo para colaboradores del repositorio.
   - **Con una Pull Request:** crea la carpeta en tu copia del repositorio y abre un PR con el título `W<semana> - <tu_usuario>`. Antes puedes ejecutar `python3 scripts/preview.py` para ver la galería con tu obra (más detalles en la [guía](PixelArt/README.md)).

   En todos los casos se comprueba automáticamente que la galería entienda tus archivos, y tu obra aparece en la web en cuanto llega a `main`.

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
│       └── participar.yml         # Formulario para participar por issue
├── .github/workflows/
│   ├── deploy-pages.yml           # Despliegue a GitHub Pages
│   ├── participation-issue.yml    # Publica la obra de una issue de participación
│   ├── validate-submissions.yml   # Revisión automática de cada Pull Request y de cada push a main
│   ├── commit-palettes.yml        # Guarda el palette.pal de retos editados a mano
│   └── weekly-challenge.yml       # Publica el reto nuevo cada lunes, actualiza la web y crea su Release
├── docs/                      # Archivos de la Galería Web (GitHub Pages)
│   ├── index.html             # Interfaz web retro de la galería
│   ├── style.css              # Estilos pixel art / retro arcade
│   ├── app.js                 # Lógica interactiva y visor modal
│   └── data.json              # Índice generado de retos y obras
├── scripts/
│   ├── build_gallery.py       # Generador del índice de obras y validador de las obras
│   ├── generate_challenge.py  # Generador semanal de challenge.md y palette.pal
│   ├── participation_issue.py # Coloca y revisa la obra de una issue de participación
│   ├── weekly_release.py      # Título, notas y .pal de la Release de cada semana
│   ├── words_es.txt           # Lista local de palabras en español de respaldo
│   └── preview.py             # Previsualización local de la galería, igual que en GitHub Pages
├── banco/
│   └── retos.json             # Banco de retos: Temas y Paletas propuestos (empieza vacío)
├── PixelArt/
│   ├── README.md              # Reglas oficiales y guía paso a paso
│   └── 2026/
│       └── w42/
│           ├── challenge.md   # Información del reto (tema y paleta Lospec)
│           ├── palette.pal    # Paleta descargable, generada desde challenge.md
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
