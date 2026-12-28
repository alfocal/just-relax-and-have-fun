/**
 * Just Relax and Have Fun - Pixel Art Gallery App
 */

document.addEventListener('DOMContentLoaded', () => {
  // Tamaño aproximado (px) al que se amplían en las tarjetas las imágenes pequeñas
  const CARD_IMAGE_SIZE = 192;
  // Máximo de colores por fila en la muestra de la paleta
  const MAX_SWATCH_COLUMNS = 16;
  // Vistas en movimiento de una obra (además de la estática): etiqueta del botón de la tarjeta y su título
  const MOVING_VIEWS = [
    { view: 'animation', badge: 'GIF', title: 'la animación' },
    { view: 'timelapse', badge: 'TIMELAPSE', title: 'el timelapse del proceso' }
  ];
  const REPO_URL = 'https://github.com/alfocal/just-relax-and-have-fun';
  // Carpeta del Autor que recuerda la hoja de participación (solo en este navegador)
  const FOLDER_STORAGE_KEY = 'just-relax-and-have-fun:carpeta';
  // Marcador del enlace de subida cuando aún no se ha escrito ninguna carpeta
  const FOLDER_PLACEHOLDER = 'tu-carpeta';
  // Carpeta válida: letras, números, «-», «_» y «.», sin empezar por punto (nada de «/» ni «..»)
  const FOLDER_PATTERN = /^[A-Za-z0-9_-][A-Za-z0-9._-]*$/;
  // El enlace histórico abre el principal. Un extra añade /extra-1 y el editor añade /dibujar.
  const WEEK_ROUTE_RE = /^#\/(\d{4})\/w(\d{1,2})(?:\/extra-([1-3]))?(?:\/(dibujar))?\/?$/i;

  const state = {
    challenges: [],
    weeks: new Map(),
    selectedWeek: 'all',
    // Pestaña elegida en cada semana (clave de la semana → número de extra; 0 = principal)
    selectedExtras: new Map(),
    selectedAuthor: 'all',
    searchQuery: '',
    currentModalItem: null,
    currentZoom: 8,
    currentBg: 'checker'
  };

  // DOM Elements
  const galleryContainer = document.getElementById('gallery-container');
  const statWeeks = document.getElementById('stat-weeks');
  const statChallenges = document.getElementById('stat-challenges');
  const statArtworks = document.getElementById('stat-artworks');
  const filterWeek = document.getElementById('filter-week');
  const filterAuthor = document.getElementById('filter-author');
  const searchInput = document.getElementById('search-input');
  const appearanceSelect = document.getElementById('appearance-select');

  // Apariencia: el script del <head> de index.html ya aplicó la guardada (y migró la clave antigua)
  const APPEARANCE_STORAGE_KEY = 'pixelart_appearance';
  const themeColorMeta = document.querySelector('meta[name="theme-color"]');
  function applyAppearance(appearance) {
    document.documentElement.setAttribute('data-appearance', appearance);
    // La barra del navegador en el móvil (y la ventana de la PWA) toma el color de fondo de la Apariencia
    if (themeColorMeta) {
      themeColorMeta.content = getComputedStyle(document.documentElement).getPropertyValue('--bg-dark').trim();
    }
  }

  function initAppearance() {
    const current = document.documentElement.getAttribute('data-appearance') || 'dark';
    applyAppearance(current);
    if (appearanceSelect) {
      appearanceSelect.value = current;
      appearanceSelect.addEventListener('change', (e) => {
        const appearance = e.target.value;
        applyAppearance(appearance);
        try {
          localStorage.setItem(APPEARANCE_STORAGE_KEY, appearance);
        } catch (err) {
          // Sin localStorage: la Apariencia dura hasta recargar
        }
      });
    }
  }
  initAppearance();

  // Modal Elements
  const modal = document.getElementById('pixel-modal');
  const modalCloseBtn = document.getElementById('modal-close-btn');
  const modalCanvasWrapper = document.getElementById('modal-canvas-wrapper');
  const modalImage = document.getElementById('modal-image');
  const modalWeek = document.getElementById('modal-week');
  const modalTitle = document.getElementById('modal-title');
  const modalAuthorName = document.getElementById('modal-author-name');
  const modalTheme = document.getElementById('modal-theme');
  const modalPalette = document.getElementById('modal-palette');
  const modalActions = document.getElementById('modal-actions');
  const zoomButtons = document.getElementById('zoom-buttons');
  const bgButtons = document.getElementById('bg-buttons');
  const viewControl = document.getElementById('view-control');
  const viewButtons = document.getElementById('view-buttons');

  // Hoja de participación
  const participationSheet = document.getElementById('participation-sheet');
  const participationWeek = document.getElementById('participation-week');
  const participationForm = document.getElementById('participation-form');
  const participationFolder = document.getElementById('participation-folder');
  const participationStatus = document.getElementById('participation-status');
  const participationUpload = document.getElementById('participation-upload');
  const participationIssue = document.getElementById('participation-issue');
  const participationDrawBlock = document.getElementById('participation-draw-block');
  const participationDraw = document.getElementById('participation-draw');
  const participationClose = document.getElementById('participation-close');
  let participationChallenge = null;
  let participationTrigger = null;

  // Editor de pixel art integrado (docs/editor.js)
  let editorReturnUrl = null;
  const pixelEditor = window.PixelArtEditor ? window.PixelArtEditor.init({
    onParticipate: (challenge, trigger) => openParticipation(challenge, trigger),
    onClose: () => {
      const fallbackUrl = urlForWeek(
        state.selectedWeek,
        state.selectedWeek === 'all' ? 0 : selectedExtraOf(state.selectedWeek)
      );
      const targetUrl = editorReturnUrl || fallbackUrl;
      editorReturnUrl = null;
      if (new URL(targetUrl, window.location.href).href !== window.location.href) {
        history.pushState(null, '', targetUrl);
      }
    }
  }) : null;

  function hasPaletteColors(challenge) {
    return Array.isArray(challenge?.palette?.colors) && challenge.palette.colors.length > 0;
  }

  function openEditorFor(challenge, trigger = null, pushRoute = true) {
    if (!pixelEditor || !hasPaletteColors(challenge)) return;
    if (pushRoute) {
      const currentHash = window.location.hash;
      const isAlreadyEditorRoute = /\/dibujar\/?$/i.test(currentHash);
      if (!isAlreadyEditorRoute) {
        editorReturnUrl = window.location.pathname + window.location.search + currentHash;
      }
      const editorUrl = urlForWeek(weekKey(challenge), challenge.extra || 0, 'dibujar');
      if (new URL(editorUrl, window.location.href).href !== window.location.href) {
        history.pushState(null, '', editorUrl);
      }
    }
    pixelEditor.open(challenge, trigger);
  }

  // Fetch Gallery Data
  async function loadGalleryData() {
    try {
      const response = await fetch('./data.json?v=' + Date.now());
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data = await response.json();
      state.challenges = data.challenges || [];
      initUI(data);
    } catch (err) {
      console.warn('No se pudo cargar data.json dinámicamente:', err);
      // Fallback si no hay data.json o está en file://
      renderFallback();
    }
  }

  function initUI(data) {
    // Cada semana conserva todos sus Retos aunque la búsqueda solo muestre algunos.
    state.challenges.forEach(challenge => {
      const key = weekKey(challenge);
      if (!state.weeks.has(key)) state.weeks.set(key, []);
      state.weeks.get(key).push(challenge);
    });

    // Actualizar contadores
    statWeeks.textContent = data.totalWeeks ?? state.weeks.size;
    statChallenges.textContent = data.totalChallenges || state.challenges.length;
    statArtworks.textContent = data.totalArtworks || countTotalArtworks(state.challenges);

    // Llenar filtros
    populateFilters();

    // Semana pedida en la dirección (#/2026/w50)
    applyWeekRoute();

    // Renderizar
    renderGallery();

    // Event Listeners
    setupEventListeners();
  }

  function countTotalArtworks(challenges) {
    let count = 0;
    challenges.forEach(c => {
      (c.submissions || []).forEach(s => {
        count += (s.artworks || []).length;
      });
    });
    return count;
  }

  function populateFilters() {
    // Semanas
    filterWeek.innerHTML = '<option value="all">Todas las semanas</option>';
    state.weeks.forEach(([c], key) => {
      const opt = document.createElement('option');
      opt.value = key;
      opt.textContent = `${c.week.toUpperCase()} (${c.year}) - ${c.theme || 'Reto'}`;
      filterWeek.appendChild(opt);
    });

    // Autores únicos
    const authors = new Set();
    state.challenges.forEach(c => {
      (c.submissions || []).forEach(s => {
        if (s.author) authors.add(s.author);
      });
    });

    filterAuthor.innerHTML = '<option value="all">Todos los autores</option>';
    Array.from(authors).sort().forEach(author => {
      const opt = document.createElement('option');
      opt.value = author;
      opt.textContent = `@${author}`;
      filterAuthor.appendChild(opt);
    });
  }

  function setupEventListeners() {
    filterWeek.addEventListener('change', (e) => {
      state.selectedWeek = e.target.value;
      if (state.selectedWeek !== 'all') state.selectedExtras.set(state.selectedWeek, 0);
      // Cada semana elegida es una entrada del historial: atrás y adelante las recorren
      history.pushState(null, '', urlForWeek(state.selectedWeek));
      renderGallery();
    });

    // Atrás/adelante del navegador o ruta escrita a mano en la barra de direcciones
    window.addEventListener('popstate', () => {
      if (applyWeekRoute()) renderGallery();
    });
    window.addEventListener('hashchange', () => {
      if (applyWeekRoute()) renderGallery();
    });

    filterAuthor.addEventListener('change', (e) => {
      state.selectedAuthor = e.target.value;
      renderGallery();
    });

    searchInput.addEventListener('input', (e) => {
      state.searchQuery = e.target.value.toLowerCase().trim();
      renderGallery();
    });

    // Modal Events
    modalCloseBtn.addEventListener('click', closeModal);
    modal.addEventListener('click', (e) => {
      if (e.target === modal) closeModal();
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && modal.classList.contains('open')) {
        closeModal();
      }
    });

    setupParticipationSheet();

    // Zoom buttons
    zoomButtons.querySelectorAll('button').forEach(btn => {
      btn.addEventListener('click', () => {
        zoomButtons.querySelectorAll('button').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const zoom = parseInt(btn.dataset.zoom, 10);
        setModalZoom(zoom);
      });
    });

    // Background buttons
    bgButtons.querySelectorAll('button').forEach(btn => {
      btn.addEventListener('click', () => {
        bgButtons.querySelectorAll('button').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const bg = btn.dataset.bg;
        setModalBg(bg);
      });
    });

    // Imagen estática / GIF animado / timelapse (solo los que tenga la obra)
    viewButtons.querySelectorAll('button').forEach(btn => {
      btn.addEventListener('click', () => {
        setModalView(btn.dataset.view);
      });
    });
  }

  function weekKey(challenge) {
    return `${challenge.year}-${challenge.week}`;
  }

  // La ruta es relativa a la página para funcionar también bajo /just-relax-and-have-fun/.
  function urlForWeek(key, extra = 0, action = '') {
    const base = window.location.pathname + window.location.search;
    if (key === 'all') return base;
    const [year, week] = key.split('-');
    const extraPart = extra ? `/extra-${extra}` : '';
    const actionPart = action ? `/${action}` : '';
    return `${base}#/${year}/${week}${extraPart}${actionPart}`;
  }

  // Si la ruta no lleva a ningún Reto, vuelve a todas las semanas sin añadir historial.
  function applyWeekRoute() {
    const match = WEEK_ROUTE_RE.exec(window.location.hash);
    const challenge = match && state.challenges.find(c =>
      Number(c.year) === Number(match[1]) && c.weekNumber === Number(match[2]) &&
      (c.extra || 0) === Number(match[3] || 0));
    const wantsEditor = Boolean(match && match[4]);
    const canOpenEditor = Boolean(challenge && wantsEditor && pixelEditor && hasPaletteColors(challenge));
    if (window.location.hash && !challenge) {
      history.replaceState(null, '', urlForWeek('all'));
    } else if (challenge && wantsEditor && !canOpenEditor) {
      history.replaceState(null, '', urlForWeek(weekKey(challenge), challenge.extra || 0));
    }
    const key = challenge ? weekKey(challenge) : 'all';
    const extra = challenge?.extra || 0;
    filterWeek.value = key;

    if (canOpenEditor) {
      if (!pixelEditor.isOpen() || pixelEditor.currentChallenge() !== challenge) {
        editorReturnUrl = urlForWeek(key, extra);
        pixelEditor.open(challenge);
      }
    } else if (pixelEditor && pixelEditor.isOpen()) {
      editorReturnUrl = null;
      pixelEditor.close(false);
    }

    if (key === state.selectedWeek && (key === 'all' || extra === selectedExtraOf(key))) return false;
    // Atrás y adelante deben poder recuperar el Reto del historial aunque un
    // filtro aplicado después lo haya ocultado.
    if (challenge && !matchesFilters(challenge)) {
      state.searchQuery = searchInput.value = '';
      state.selectedAuthor = filterAuthor.value = 'all';
    }
    state.selectedWeek = key;
    if (challenge) state.selectedExtras.set(key, extra);
    return true;
  }

  function selectedExtraOf(key) {
    return state.selectedExtras.get(key) || 0;
  }

  function submissionsForAuthor(challenge) {
    return (challenge.submissions || []).filter(
      sub => state.selectedAuthor === 'all' || sub.author === state.selectedAuthor
    );
  }

  function matchesFilters(challenge) {
    const submissions = submissionsForAuthor(challenge);
    if (state.selectedAuthor !== 'all' && !submissions.length) return false;

    const q = state.searchQuery;
    if (!q) return true;
    const matches = text => String(text || '').toLowerCase().includes(q);
    return [challenge.theme, challenge.palette?.name, challenge.week, challenge.year].some(matches) ||
      submissions.some(sub => matches(`@${sub.author}`) ||
        (sub.artworks || []).some(art => matches(art.name)));
  }

  function renderGallery() {
    galleryContainer.innerHTML = '';
    state.weeks.forEach((week, key) => {
      if (state.selectedWeek !== 'all' && key !== state.selectedWeek) return;
      const challenges = week.filter(matchesFilters);
      if (!challenges.length) return;

      const selected = challenges.find(c => (c.extra || 0) === selectedExtraOf(key)) || challenges[0];
      // Una búsqueda puede cambiar la pestaña visible. Comparte esa pestaña sin añadir
      // una entrada al historial por cada carácter que se escribe.
      if ((selected.extra || 0) !== selectedExtraOf(key)) {
        state.selectedExtras.set(key, selected.extra || 0);
        if (key === state.selectedWeek) history.replaceState(null, '', urlForWeek(key, selected.extra || 0));
      }
      galleryContainer.appendChild(createChallengeCard(selected, challenges));
    });

    if (galleryContainer.children.length === 0) {
      galleryContainer.innerHTML = `
        <div class="empty-state">
          <p>👾 No se encontraron Retos u Obras con los filtros actuales.</p>
        </div>
      `;
    }
  }

  function challengeTabs(selected, challenges) {
    const navigation = document.createElement('nav');
    navigation.className = 'challenge-tabs';
    navigation.setAttribute('aria-label', `Retos de la semana ${selected.weekNumber} (${selected.year})`);
    challenges.forEach(challenge => {
      const link = document.createElement('a');
      link.textContent = challenge.extra ? `Extra ${challenge.extra}` : 'Principal';
      link.href = urlForWeek(weekKey(challenge), challenge.extra);
      if (challenge === selected) link.setAttribute('aria-current', 'page');
      // Con todas las semanas a la vista, la pestaña cambia solo esa tarjeta y no filtra
      // por su semana. Con una semana elegida, la pestaña entra en la dirección y el historial.
      link.addEventListener('click', event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (state.selectedWeek === 'all') {
          state.selectedExtras.set(weekKey(challenge), challenge.extra || 0);
        } else {
          if (link.href === window.location.href) return;
          history.pushState(null, '', link.href);
          applyWeekRoute();
        }
        renderGallery();
        // Al volver a pintar, el foco sigue en la pestaña pulsada de su tarjeta.
        Array.from(galleryContainer.querySelectorAll('.challenge-tabs a'))
          .find(tab => tab.href === link.href)?.focus();
      });
      navigation.appendChild(link);
    });
    return navigation;
  }

  function extraRequest(challenge) {
    // Para pedir el siguiente cuentan todos los Retos de la semana, incluso los que oculta el filtro.
    const count = state.weeks.get(weekKey(challenge)).length - 1;
    const footer = document.createElement('footer');
    footer.className = 'extra-request';
    if (count >= 3) {
      footer.textContent = '✅ Todos los Retos generados';
      return footer;
    }

    const previous = count ? `Reto extra ${count}` : 'Reto principal';
    const params = new URLSearchParams({
      template: 'reto-extra.yml',
      semana: `${challenge.year}/${challenge.week}`,
      extra: count + 1
    });
    footer.innerHTML = `
      <span>Para pedir el extra ${count + 1} necesitas una Obra publicada en el <strong>${previous}</strong> de esta semana.</span>
      <a class="retro-btn btn-secondary" href="${REPO_URL}/issues/new?${params}" target="_blank" rel="noopener">
        🎲 Generar Reto extra (${count}/3)
      </a>
    `;
    return footer;
  }

  function createChallengeCard(challenge, challenges) {
    const card = document.createElement('section');
    card.className = 'challenge-card';
    if (challenges.length > 1 || challenge.extra) {
      card.appendChild(challengeTabs(challenge, challenges));
    }

    // Header del reto
    const header = document.createElement('div');
    header.className = 'challenge-header';
    header.innerHTML = `
      <div class="challenge-heading-group">
        <span class="week-tag">${challenge.week.toUpperCase()} · ${challenge.year}</span>
        <h2 class="challenge-theme-title">Tema: <span>${escapeHtml(challenge.theme || 'Libre')}</span></h2>
        ${mentionHtml('propuesto', challenge.proposedBy?.theme)}
        ${mentionHtml('Solicitado', challenge.requestedBy)}
      </div>
      <div class="challenge-header-actions">
        ${challenge.dates ? `<span class="challenge-dates">📅 ${escapeHtml(challenge.dates)}</span>` : ''}
        ${hasPaletteColors(challenge) ? '<button type="button" class="retro-btn btn-draw">🎨 Dibujar</button>' : ''}
        <button type="button" class="retro-btn btn-participate" aria-haspopup="dialog">✏️ Participa</button>
      </div>
    `;
    const drawBtn = header.querySelector('.btn-draw');
    if (drawBtn) {
      drawBtn.addEventListener('click', () => openEditorFor(challenge, drawBtn, true));
    }
    const participateBtn = header.querySelector('.btn-participate');
    participateBtn.addEventListener('click', () => openParticipation(challenge, participateBtn));
    card.appendChild(header);

    // Barra de metadatos (Paleta Lospec)
    const metaBar = document.createElement('div');
    metaBar.className = 'challenge-meta-bar';

    const paletteName = challenge.palette?.name || 'Paleta aleatoria';
    const paletteUrl = challenge.palette?.url || 'https://lospec.com/palette-list/random';
    const colors = challenge.palette?.colors || [];
    const paletteFile = challenge.palette?.file;
    const paletteCreator = challenge.palette?.creator;

    let swatchesHtml = '';
    if (colors.length > 0) {
      // Cuadrícula con filas equilibradas: 64 colores → 4 × 16, 60 → 4 × 15, 12 → 1 × 12
      const rows = Math.ceil(colors.length / MAX_SWATCH_COLUMNS);
      const columns = Math.ceil(colors.length / rows);
      swatchesHtml = `
        <div class="swatches-container" title="Colores de la paleta" style="--swatch-columns: ${columns}">
          ${colors.map(c => `
            <span class="color-swatch" style="background-color: ${escapeHtml(c)}" title="${escapeHtml(c)}" onclick="navigator.clipboard.writeText('${escapeHtml(c)}')"></span>
          `).join('')}
        </div>
      `;
    }

    metaBar.innerHTML = `
      <div class="palette-info">
        <span>🎨 Paleta:</span>
        <a href="${escapeHtml(paletteUrl)}" target="_blank" rel="noopener" class="palette-link">
          ${escapeHtml(paletteName)} ↗
        </a>
        ${paletteCreator ? `<span class="palette-creator" title="Creador de la Paleta en Lospec">creada por ${escapeHtml(paletteCreator)}</span>` : ''}
        ${mentionHtml('propuesta', challenge.proposedBy?.palette)}
        ${paletteFile ? `
          <a href="${escapeHtml(assetUrl(paletteFile.path))}" download="${escapeHtml(paletteFile.filename)}" class="btn-icon" title="Descargar la paleta (${escapeHtml(paletteFile.filename)})">⬇️ .pal</a>
        ` : ''}
      </div>
      ${swatchesHtml}
    `;
    card.appendChild(metaBar);

    // Cuadrícula de obras
    const grid = document.createElement('div');
    grid.className = 'artworks-grid';

    // Cada obra en su sitio según cuándo llegó, aunque sean del mismo autor
    // (a igualdad de fecha, se mantiene el orden por nombre de data.json)
    const entries = submissionsForAuthor(challenge)
      .flatMap(sub => (sub.artworks || []).map(artwork => ({ sub, artwork })))
      .sort((a, b) => a.artwork.arrivedAt - b.artwork.arrivedAt);

    entries.forEach(({ sub, artwork }) => {
      grid.appendChild(createArtworkCard(challenge, sub, artwork));
    });

    if (entries.length === 0) {
      grid.innerHTML = `
        <div class="empty-state" style="grid-column: 1 / -1; padding: 2rem 1rem;">
          <p>Aún no hay Obras para este Reto. ¡Sé el primero en participar! 🎨</p>
        </div>
      `;
    }

    card.append(grid, extraRequest(challenge));
    return card;
  }

  function createArtworkCard(challenge, submission, artwork) {
    // Las obras se ven quietas hasta que se pulsa ▶ GIF o ▶ TIMELAPSE
    let view = 'still';
    const card = document.createElement('div');
    card.className = 'artwork-card';

    // Frame
    const frame = document.createElement('div');
    frame.className = 'artwork-frame checker-bg';
    frame.title = 'Haz clic para ampliar con zoom pixel-perfect';

    const imgEl = document.createElement('img');
    imgEl.alt = `${challenge.theme} por @${submission.author}`;
    imgEl.className = 'pixel-art-view';
    imgEl.loading = 'lazy';
    imgEl.style.width = cardImageWidth([artwork.image, artwork.animation, artwork.timelapse]);
    showArtworkImage(imgEl, artwork, view);
    frame.appendChild(imgEl);

    // Un botón por vista en movimiento: pulsarlo la pone y pulsarlo otra vez vuelve a la estática
    const views = MOVING_VIEWS.filter(v => viewFile(artwork, v.view));
    if (views.length > 0) {
      const viewsBar = document.createElement('div');
      viewsBar.className = 'artwork-views';
      const buttons = views.map(v => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'artwork-badge';
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          view = view === v.view ? 'still' : v.view;
          updateButtons();
          showArtworkImage(imgEl, artwork, view);
        });
        viewsBar.appendChild(btn);
        return btn;
      });
      const updateButtons = () => {
        views.forEach((v, i) => {
          const active = view === v.view;
          buttons[i].textContent = `${active ? '⏸' : '▶'} ${v.badge}`;
          buttons[i].title = active ? 'Ver la imagen estática' : `Ver ${v.title}`;
          buttons[i].setAttribute('aria-pressed', active);
        });
      };
      updateButtons();
      frame.appendChild(viewsBar);
    }
    frame.addEventListener('click', () => {
      openModal(challenge, submission, artwork, view);
    });

    // Footer con autor y botón de descarga o fuente
    const footer = document.createElement('div');
    footer.className = 'artwork-footer';

    const authorLink = document.createElement('span');
    authorLink.className = 'author-pill';
    authorLink.textContent = `@${submission.author}`;
    footer.appendChild(authorLink);

    const actions = document.createElement('div');
    actions.className = 'artwork-actions';

    // Archivos fuente de este diseño (.aseprite, .psd...)
    (artwork.sources || []).forEach(source => {
      const srcBtn = document.createElement('a');
      srcBtn.href = assetUrl(source.path);
      srcBtn.download = source.filename;
      srcBtn.className = 'btn-icon';
      srcBtn.title = `Descargar archivo fuente (${source.filename})`;
      srcBtn.textContent = `💾 ${source.filename.slice(source.filename.lastIndexOf('.'))}`;
      actions.appendChild(srcBtn);
    });

    // Botón ampliar
    const zoomBtn = document.createElement('button');
    zoomBtn.className = 'btn-icon btn-zoom';
    zoomBtn.title = 'Ver en grande';
    zoomBtn.innerHTML = '🔍';
    zoomBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      openModal(challenge, submission, artwork, view);
    });
    actions.appendChild(zoomBtn);

    footer.appendChild(actions);

    card.appendChild(frame);
    card.appendChild(footer);
    return card;
  }

  // Hoja de participación: pide la carpeta del Autor, la recuerda y ofrece dos vías:
  // la página de subida de GitHub en main, ya en la carpeta del Autor dentro del Reto
  // (GitHub admite así una carpeta que aún no existe), o el formulario de issue
  // participar.yml con la semana, el extra y la carpeta por URL (un bot publica la Obra)
  function cleanFolder(value) {
    const folder = String(value || '').trim().replace(/^@+/, '');
    if (!folder) return { ok: true, folder: '' };
    if (folder.toLowerCase() === '_extras') {
      return { ok: false, folder: '', error: 'La carpeta _extras está reservada. Usa tu carpeta de Autor.' };
    }
    return FOLDER_PATTERN.test(folder) ? { ok: true, folder } : { ok: false, folder: '' };
  }

  function readSavedFolder() {
    try {
      return cleanFolder(localStorage.getItem(FOLDER_STORAGE_KEY)).folder;
    } catch (e) {
      return '';
    }
  }

  function saveFolder(folder) {
    try {
      if (folder) localStorage.setItem(FOLDER_STORAGE_KEY, folder);
      else localStorage.removeItem(FOLDER_STORAGE_KEY);
    } catch (e) {
      // Sin localStorage (modo privado estricto): la carpeta dura solo esta visita
    }
  }

  function uploadUrl(challenge, folder) {
    const path = ['PixelArt', challenge.year, challenge.week];
    if (challenge.extra) path.push('_extras', challenge.extra);
    path.push(folder || FOLDER_PLACEHOLDER);
    return `${REPO_URL}/upload/main/${path.map(part => encodeURIComponent(String(part))).join('/')}`;
  }

  // Los parámetros son los `id` de los campos del formulario; sin carpeta, el bot usa el usuario de GitHub
  function issueUrl(challenge, folder) {
    const params = new URLSearchParams({ template: 'participar.yml', semana: `${challenge.year}/${challenge.week}` });
    if (challenge.extra) params.set('extra', challenge.extra);
    if (folder) params.set('carpeta', folder);
    return `${REPO_URL}/issues/new?${params}`;
  }

  function updateParticipation() {
    const check = cleanFolder(participationFolder.value);
    participationUpload.href = uploadUrl(participationChallenge, check.folder);
    participationIssue.href = issueUrl(participationChallenge, check.folder);
    participationFolder.setAttribute('aria-invalid', check.ok ? 'false' : 'true');
    participationStatus.classList.toggle('error', !check.ok);
    participationStatus.textContent = check.ok
      ? 'Se guarda en este navegador para la próxima vez.'
      : check.error || 'Escribe solo el nombre de la carpeta: letras, números, guiones, guiones bajos y puntos.';
    return check;
  }

  function openParticipation(challenge, trigger) {
    participationChallenge = challenge;
    participationTrigger = trigger;
    const destination = challenge.extra ? `Reto extra ${challenge.extra}` : 'Reto principal';
    participationWeek.textContent =
      `Subirás tu Obra al ${destination} de la semana ${challenge.weekNumber} (${challenge.year}), con el Tema «${challenge.theme}».`;
    participationFolder.value = readSavedFolder();
    if (participationDrawBlock) {
      const showDraw = hasPaletteColors(challenge) && !(pixelEditor && pixelEditor.isOpen());
      participationDrawBlock.hidden = !showDraw;
    }
    updateParticipation();
    participationSheet.showModal();
    participationFolder.focus();
  }

  function closeParticipation() {
    if (participationSheet.open) participationSheet.close();
  }

  function setupParticipationSheet() {
    // La carpeta se guarda al escribirla (si es válida), aunque luego se cierre la hoja sin subir nada
    participationFolder.addEventListener('input', () => {
      const check = updateParticipation();
      if (check.ok) saveFolder(check.folder);
    });
    participationClose.addEventListener('click', closeParticipation);
    // Pulsar fuera de la hoja (en el fondo) la cierra
    participationSheet.addEventListener('click', (e) => {
      if (e.target === participationSheet) closeParticipation();
    });
    // Escape cierra el diálogo por sí solo; al cerrarse, el foco vuelve al botón «Participa»
    participationSheet.addEventListener('close', () => {
      if (participationTrigger && participationTrigger.isConnected) participationTrigger.focus();
      participationTrigger = null;
    });
    [participationUpload, participationIssue].forEach(link => link.addEventListener('click', (e) => {
      const check = updateParticipation();
      if (!check.ok) {
        e.preventDefault();
        participationFolder.focus();
        return;
      }
      // El enlace tiene que seguir en el documento mientras el navegador lo abre
      setTimeout(closeParticipation, 0);
    }));
    // Intro en el campo equivale a pulsar «Subir archivos en GitHub»
    participationForm.addEventListener('submit', (e) => {
      e.preventDefault();
      participationUpload.click();
    });
    if (participationDraw) {
      participationDraw.addEventListener('click', () => {
        const challenge = participationChallenge;
        const trigger = participationTrigger;
        closeParticipation();
        if (challenge) openEditorFor(challenge, trigger, true);
      });
    }
  }

  // Modal Functions
  // Se abre con la obra como estuviera en su tarjeta: quieta, animada o con el timelapse
  function openModal(challenge, submission, artwork, view = 'still') {
    const image = artwork.image;
    state.currentModalItem = { challenge, submission, artwork };

    viewButtons.querySelectorAll('button').forEach(btn => {
      btn.hidden = !viewFile(artwork, btn.dataset.view);
    });
    viewControl.hidden = !MOVING_VIEWS.some(v => viewFile(artwork, v.view));
    setModalView(view);
    modalImage.alt = image.filename;
    modalWeek.textContent = `${challenge.week.toUpperCase()} · ${challenge.year}` +
      (challenge.extra ? ` · Extra ${challenge.extra}` : '');
    modalTitle.innerHTML = breakableName(artwork.name);
    modalAuthorName.textContent = `@${submission.author}`;
    const proposedBy = challenge.proposedBy || {};
    modalTheme.textContent = (challenge.theme || 'Libre') + (proposedBy.theme ? `, propuesto por @${proposedBy.theme}` : '');
    const paletteCreator = challenge.palette?.creator;
    modalPalette.textContent = (challenge.palette?.name || 'Lospec') + (paletteCreator ? `, creada por ${paletteCreator}` : '')
      + (proposedBy.palette ? `, propuesta por @${proposedBy.palette}` : '');

    // Acciones del modal: la imagen, su GIF, su timelapse, sus otras versiones (p. ej. 32x32) y sus archivos fuente
    const downloadLink = (file, icon, extraClass) => `
      <a href="${escapeHtml(assetUrl(file.path))}" download="${escapeHtml(file.filename)}" class="retro-btn ${extraClass}" style="text-align: center; justify-content: center;">
        ${icon} Descargar ${breakableName(file.filename)}
      </a>
    `;
    modalActions.innerHTML = [
      ...[image, artwork.animation, artwork.timelapse, ...(artwork.variants || [])].filter(Boolean).map(file => downloadLink(file, '⬇️', '')),
      ...(artwork.sources || []).map(file => downloadLink(file, '💾', 'btn-secondary'))
    ].join('');

    setModalZoom(state.currentZoom);
    setModalBg(state.currentBg);

    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
    document.body.classList.add('modal-open');
  }

  function closeModal() {
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('modal-open');
    // Quitar el src (en vez de vaciarlo) evita que salte onerror y pida una ruta inexistente
    modalImage.onerror = null;
    modalImage.removeAttribute('src');
    delete modalImage.dataset.request;
  }

  function setModalView(view) {
    viewButtons.querySelectorAll('button').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.view === view);
    });
    showArtworkImage(modalImage, state.currentModalItem.artwork, view);
  }

  function setModalZoom(zoomFactor) {
    state.currentZoom = zoomFactor;
    // Base 32px multiplicado por el factor (o escalado relativo)
    // Para 32x32: 2x=64px, 4x=128px, 8x=256px, 12x=384px, 16x=512px
    // Solo el ancho: el alto sale del aspect-ratio y así, si no cabe, se reduce sin deformarse
    const pxSize = 32 * zoomFactor;
    modalImage.style.width = `${pxSize}px`;
  }

  function setModalBg(bgType) {
    state.currentBg = bgType;
    modalCanvasWrapper.className = 'modal-preview-wrapper';
    if (bgType === 'checker') {
      modalCanvasWrapper.classList.add('checker-bg');
    } else if (bgType === 'dark') {
      modalCanvasWrapper.classList.add('bg-dark');
    } else if (bgType === 'light') {
      modalCanvasWrapper.classList.add('bg-light');
    }
  }

  // Archivo de cada vista de la obra (null si no la tiene): 'still' es la imagen estática;
  // 'animation', su GIF animado (si solo hay GIF, la propia imagen); 'timelapse', el del proceso
  function viewFile(artwork, view) {
    if (view === 'animation') return artwork.animation || (artwork.image.animated ? artwork.image : null);
    if (view === 'timelapse') return artwork.timelapse || null;
    return artwork.image;
  }

  // Ancho de la obra en la tarjeta: las imágenes pequeñas (p. ej. un GIF exportado a 32×32) se amplían
  // a un múltiplo entero de su tamaño hasta unos CARD_IMAGE_SIZE px. Se calcula con la versión más
  // pequeña para que todas las vistas (estática, GIF, timelapse) se vean igual de grandes al alternar.
  function cardImageWidth(files) {
    const sized = files.filter(file => file && file.width && file.height);
    if (sized.length === 0) return '';
    const base = sized.reduce((a, b) => (b.width < a.width ? b : a));
    const scale = Math.max(1, Math.floor(CARD_IMAGE_SIZE / Math.max(base.width, base.height)));
    return `${base.width * scale}px`;
  }

  // Pone en imgEl una vista de la obra. Si la obra solo tiene el GIF, la versión
  // estática es su primer fotograma.
  let imageRequests = 0;
  function showArtworkImage(imgEl, artwork, view) {
    const file = viewFile(artwork, view);
    // Si se cambia de imagen antes de que llegue el primer fotograma, este se descarta
    const request = imgEl.dataset.request = String(++imageRequests);
    if (view !== 'still' || !file.animated) {
      setPixelArtSrc(imgEl, file.path);
      return;
    }
    firstFrameUrl(file.path).then(url => {
      if (imgEl.dataset.request !== request) return;
      imgEl.onerror = null;
      imgEl.src = url;
    });
  }

  // Primer fotograma de cada GIF, dibujado en un canvas (se guarda para no repetirlo)
  const firstFrames = new Map();
  function firstFrameUrl(path) {
    if (!firstFrames.has(path)) {
      firstFrames.set(path, new Promise(resolve => {
        const img = new Image();
        img.onload = () => {
          const canvas = document.createElement('canvas');
          canvas.width = img.naturalWidth;
          canvas.height = img.naturalHeight;
          canvas.getContext('2d').drawImage(img, 0, 0);
          resolve(canvas.toDataURL());
        };
        setPixelArtSrc(img, path);
      }));
    }
    return firstFrames.get(path);
  }

  // Pide la imagen en PixelArt/... y, si falla (raíz del repo servida con http.server), en ../PixelArt/...
  function setPixelArtSrc(imgEl, path) {
    let fallbackTried = false;
    imgEl.onerror = () => {
      if (!fallbackTried) {
        fallbackTried = true;
        imgEl.src = '../' + assetUrl(path);
      }
    };
    imgEl.src = assetUrl(path);
  }

  // Codifica cada tramo de la ruta para que funcionen nombres con espacios, # o ?
  function assetUrl(path) {
    return path.split('/').map(encodeURIComponent).join('/');
  }

  // Nombres largos sin espacios (wally_Monkey_island_cartographer): permite
  // partir la línea después de "_", "-" o "." en vez de en mitad de una palabra
  function breakableName(str) {
    return escapeHtml(str).replace(/([_.-])/g, '$1<wbr>');
  }

  // Perfil de quien hizo una Propuesta o solicitó un Reto extra.
  function mentionHtml(word, user) {
    if (!user) return '';
    const profile = `https://github.com/${encodeURIComponent(user)}`;
    return `<span class="proposal-mention">${word} por <a href="${escapeHtml(profile)}" target="_blank" rel="noopener">@${escapeHtml(user)}</a></span>`;
  }

  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  function renderFallback() {
    galleryContainer.innerHTML = `
      <div class="empty-state">
        <p>⚠️ No se pudo cargar el archivo <code>data.json</code>.</p>
        <p style="margin-top: 0.5rem; font-size: 0.85rem;">Si estás ejecutando en local, genera el índice con <code>python3 scripts/build_gallery.py</code>, sirve la raíz del repositorio con <code>python3 -m http.server</code> y abre <code>/docs/</code>.</p>
      </div>
    `;
  }

  // Inicio
  loadGalleryData();
});
