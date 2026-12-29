/**
 * Just Relax and Have Fun - Editor de pixel art 32×32 integrado en la galería
 *
 * Funciona con JS vanilla sin dependencias ni paso de build.
 * Se inicializa desde app.js mediante window.PixelArtEditor.init({ onParticipate, onClose }).
 */

(function () {
  'use strict';

  const GRID_SIZE = 32;
  const PIXEL_COUNT = GRID_SIZE * GRID_SIZE;
  const MAX_HISTORY = 50;
  const MIN_ZOOM = 1;
  const MAX_ZOOM = 8;
  const ZOOM_EPSILON = 0.01;
  const TAP_MOVE_TOLERANCE = 16;
  const DRAFT_STORAGE_PREFIX = 'just-relax-and-have-fun:borrador:';

  function normalizeHex(color) {
    if (typeof color !== 'string') return '';
    const trimmed = color.trim().toLowerCase();
    if (/^#[0-9a-f]{6}$/.test(trimmed)) return trimmed;
    if (/^#[0-9a-f]{3}$/.test(trimmed)) {
      return '#' + trimmed[1] + trimmed[1] + trimmed[2] + trimmed[2] + trimmed[3] + trimmed[3];
    }
    return '';
  }

  function themeSlug(theme) {
    const cleaned = String(theme || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '');
    return cleaned || 'obra';
  }

  function draftKeyFor(challenge) {
    const extraPart = challenge.extra ? `-extra-${challenge.extra}` : '';
    return `${DRAFT_STORAGE_PREFIX}${challenge.year}-${challenge.week}${extraPart}`;
  }

  function exportFilename(challenge, scale) {
    const slug = themeSlug(challenge.theme);
    return scale > 1 ? `${slug}_${scale}x.png` : `${slug}.png`;
  }

  function init(callbacks = {}) {
    const onParticipate = callbacks.onParticipate || (() => {});
    const onClose = callbacks.onClose || (() => {});

    // Elementos del DOM del Editor
    const overlay = document.getElementById('pixel-editor');
    if (!overlay) return null;

    const closeBtn = document.getElementById('editor-close-btn');
    const weekBadge = document.getElementById('editor-week');
    const themeLabel = document.getElementById('editor-theme');
    const paletteNameEl = document.getElementById('editor-palette-name');
    const paletteCountEl = document.getElementById('editor-palette-count');
    const paletteGrid = document.getElementById('editor-palette');
    const activeColorPreview = document.getElementById('editor-active-color');
    const activeColorHex = document.getElementById('editor-active-hex');

    const stage = document.getElementById('editor-stage');
    const canvasFrame = document.getElementById('editor-canvas-frame');
    const checkerCanvas = document.getElementById('editor-checker');
    const checkerCtx = checkerCanvas ? checkerCanvas.getContext('2d') : null;
    const canvas = document.getElementById('editor-canvas');
    const ctx = canvas.getContext('2d');
    const gridOverlay = document.getElementById('editor-grid-overlay');
    const mirrorGuide = document.getElementById('editor-mirror-guide');
    const zoomPill = document.getElementById('editor-zoom-pill');
    const coordsEl = document.getElementById('editor-coords');
    const statusEl = document.getElementById('editor-status');

    const toolButtons = overlay.querySelectorAll('[data-tool]');
    const undoBtn = document.getElementById('editor-undo');
    const redoBtn = document.getElementById('editor-redo');
    const mirrorBtn = document.getElementById('editor-mirror');
    const gridBtn = document.getElementById('editor-grid');
    const clearBtn = document.getElementById('editor-clear');

    const bgButtons = overlay.querySelectorAll('[data-editor-bg]');
    const zoomButtons = overlay.querySelectorAll('[data-editor-zoom]');
    const scaleButtons = overlay.querySelectorAll('[data-export-scale]');

    const downloadBtn = document.getElementById('editor-download');
    const copyBtn = document.getElementById('editor-copy');
    const participateBtn = document.getElementById('editor-participate');

    // Estado interno del Editor
    const state = {
      open: false,
      challenge: null,
      trigger: null,
      palette: [],
      pixels: new Array(PIXEL_COUNT).fill(null),
      activeColor: null,
      tool: 'pencil',
      mirrorX: false,
      showGrid: true,
      bg: 'checker',
      zoom: 1,
      exportScale: 1,
      baseSize: 320,
      panX: 0,
      panY: 0,
      history: [],
      historyIndex: -1,
      statusTimer: null
    };

    // Estado de punteros (ratón y táctil)
    const activePointers = new Map();
    let isDrawing = false;
    let drawPointerId = null;
    let strokeTool = 'pencil';
    let lastPixelX = -1;
    let lastPixelY = -1;
    let strokeChanged = false;
    let strokeBeforeSnapshot = null;

    let isPanning = false;
    let isPinchPanning = false;
    let panPointerId = null;
    let panLastMidX = 0;
    let panLastMidY = 0;
    let pinchLastDist = 0;
    let pendingTap = null;
    let hadMultiTouch = false;

    function buildGridOverlay() {
      if (!gridOverlay || gridOverlay.tagName.toLowerCase() !== 'svg') return;
      const segments = [];
      for (let i = 1; i < GRID_SIZE; i += 1) {
        segments.push(`M${i} 0V${GRID_SIZE}`, `M0 ${i}H${GRID_SIZE}`);
      }
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', segments.join(' '));
      gridOverlay.replaceChildren(path);
    }

    function renderChecker() {
      if (!checkerCtx) return;
      const styles = getComputedStyle(document.documentElement);
      const light = styles.getPropertyValue('--checker-light').trim() || '#1e2235';
      const dark = styles.getPropertyValue('--checker-dark').trim() || '#151827';
      for (let y = 0; y < GRID_SIZE; y += 1) {
        for (let x = 0; x < GRID_SIZE; x += 1) {
          checkerCtx.fillStyle = (x + y) % 2 === 0 ? light : dark;
          checkerCtx.fillRect(x, y, 1, 1);
        }
      }
    }

    function setStatus(message, isError = false) {
      if (!statusEl) return;
      clearTimeout(state.statusTimer);
      statusEl.textContent = message;
      statusEl.classList.toggle('is-error', isError);
      if (message) {
        state.statusTimer = setTimeout(() => {
          statusEl.textContent = '';
          statusEl.classList.remove('is-error');
        }, 4000);
      }
    }

    function readDraft(challenge, paletteSet) {
      try {
        const raw = localStorage.getItem(draftKeyFor(challenge));
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        if (!parsed || !Array.isArray(parsed.pixels) || parsed.pixels.length !== PIXEL_COUNT) {
          return null;
        }
        return parsed.pixels.map(color => {
          const hex = normalizeHex(color);
          return hex && paletteSet.has(hex) ? hex : null;
        });
      } catch (err) {
        return null;
      }
    }

    function saveDraft() {
      if (!state.challenge) return;
      try {
        const key = draftKeyFor(state.challenge);
        const hasAnyPixel = state.pixels.some(Boolean);
        if (!hasAnyPixel) {
          localStorage.removeItem(key);
        } else {
          localStorage.setItem(key, JSON.stringify({ v: 1, pixels: state.pixels }));
        }
      } catch (err) {
        // Sin localStorage (modo privado estricto o cuota llena): el dibujo sigue en memoria
      }
    }

    function resetHistory() {
      state.history = [state.pixels.slice()];
      state.historyIndex = 0;
      updateHistoryButtons();
    }

    function pushHistory() {
      state.history = state.history.slice(0, state.historyIndex + 1);
      state.history.push(state.pixels.slice());
      if (state.history.length > MAX_HISTORY + 1) {
        state.history.shift();
      }
      state.historyIndex = state.history.length - 1;
      updateHistoryButtons();
    }

    function updateHistoryButtons() {
      undoBtn.disabled = state.historyIndex <= 0;
      redoBtn.disabled = state.historyIndex >= state.history.length - 1;
    }

    function undo() {
      if (state.historyIndex <= 0) return;
      state.historyIndex -= 1;
      state.pixels = state.history[state.historyIndex].slice();
      renderCanvas();
      updateHistoryButtons();
      saveDraft();
    }

    function redo() {
      if (state.historyIndex >= state.history.length - 1) return;
      state.historyIndex += 1;
      state.pixels = state.history[state.historyIndex].slice();
      renderCanvas();
      updateHistoryButtons();
      saveDraft();
    }

    function renderCanvas() {
      ctx.clearRect(0, 0, GRID_SIZE, GRID_SIZE);
      for (let y = 0; y < GRID_SIZE; y += 1) {
        const rowOffset = y * GRID_SIZE;
        for (let x = 0; x < GRID_SIZE; x += 1) {
          const color = state.pixels[rowOffset + x];
          if (color) {
            ctx.fillStyle = color;
            ctx.fillRect(x, y, 1, 1);
          }
        }
      }
    }

    function setPixel(x, y, color) {
      if (x < 0 || x >= GRID_SIZE || y < 0 || y >= GRID_SIZE) return false;
      const idx = y * GRID_SIZE + x;
      if (state.pixels[idx] === color) return false;
      state.pixels[idx] = color;
      if (color) {
        ctx.fillStyle = color;
        ctx.fillRect(x, y, 1, 1);
      } else {
        ctx.clearRect(x, y, 1, 1);
      }
      return true;
    }

    function plotWithMirror(x, y, color) {
      let changed = setPixel(x, y, color);
      if (state.mirrorX) {
        const mx = GRID_SIZE - 1 - x;
        if (setPixel(mx, y, color)) changed = true;
      }
      return changed;
    }

    // Interpolación de Bresenham para que los trazos rápidos no dejen huecos
    function drawLine(x0, y0, x1, y1, color) {
      let changed = false;
      let dx = Math.abs(x1 - x0);
      let dy = Math.abs(y1 - y0);
      const sx = x0 < x1 ? 1 : -1;
      const sy = y0 < y1 ? 1 : -1;
      let err = dx - dy;

      let x = x0;
      let y = y0;
      while (true) {
        if (plotWithMirror(x, y, color)) changed = true;
        if (x === x1 && y === y1) break;
        const e2 = 2 * err;
        if (e2 > -dy) {
          err -= dy;
          x += sx;
        }
        if (e2 < dx) {
          err += dx;
          y += sy;
        }
      }
      return changed;
    }

    function floodFillSingle(startX, startY, fillColor) {
      if (startX < 0 || startX >= GRID_SIZE || startY < 0 || startY >= GRID_SIZE) return false;
      const targetColor = state.pixels[startY * GRID_SIZE + startX];
      if (targetColor === fillColor) return false;

      const stack = [[startX, startY]];
      let changed = false;
      while (stack.length > 0) {
        const [x, y] = stack.pop();
        if (x < 0 || x >= GRID_SIZE || y < 0 || y >= GRID_SIZE) continue;
        const idx = y * GRID_SIZE + x;
        if (state.pixels[idx] !== targetColor) continue;
        state.pixels[idx] = fillColor;
        changed = true;
        stack.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]);
      }
      return changed;
    }

    function floodFill(x, y, fillColor) {
      let changed = floodFillSingle(x, y, fillColor);
      if (state.mirrorX) {
        const mx = GRID_SIZE - 1 - x;
        if (floodFillSingle(mx, y, fillColor)) changed = true;
      }
      if (changed) renderCanvas();
      return changed;
    }

    function pickColorAt(x, y) {
      if (x < 0 || x >= GRID_SIZE || y < 0 || y >= GRID_SIZE) return;
      const picked = state.pixels[y * GRID_SIZE + x];
      if (picked) {
        setActiveColor(picked);
        setTool('pencil');
      } else {
        setTool('eraser');
      }
    }

    function setActiveColor(hex) {
      state.activeColor = hex;
      if (activeColorPreview) {
        activeColorPreview.style.backgroundColor = hex || 'transparent';
        activeColorPreview.classList.toggle('checker-bg', !hex);
      }
      if (activeColorHex) {
        activeColorHex.textContent = hex ? hex.toUpperCase() : 'Transparente';
      }
      paletteGrid.querySelectorAll('.editor-swatch').forEach(btn => {
        const selected = btn.dataset.color === hex;
        btn.classList.toggle('active', selected);
        btn.setAttribute('aria-pressed', String(selected));
      });
    }

    function setTool(tool) {
      state.tool = tool;
      toolButtons.forEach(btn => {
        const active = btn.dataset.tool === tool;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-pressed', String(active));
      });
    }

    function setMirror(enabled) {
      state.mirrorX = enabled;
      mirrorBtn.classList.toggle('active', enabled);
      mirrorBtn.setAttribute('aria-pressed', String(enabled));
      mirrorGuide.hidden = !enabled;
    }

    function setGrid(enabled) {
      state.showGrid = enabled;
      gridBtn.classList.toggle('active', enabled);
      gridBtn.setAttribute('aria-pressed', String(enabled));
      gridOverlay.hidden = !enabled;
    }

    function setBackground(bg) {
      state.bg = bg;
      canvasFrame.classList.remove('bg-dark', 'bg-light');
      if (bg === 'dark') canvasFrame.classList.add('bg-dark');
      else if (bg === 'light') canvasFrame.classList.add('bg-light');
      if (checkerCanvas) checkerCanvas.hidden = bg !== 'checker';

      bgButtons.forEach(btn => {
        const active = btn.dataset.editorBg === bg;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-pressed', String(active));
      });
    }

    function setExportScale(scale) {
      state.exportScale = scale;
      scaleButtons.forEach(btn => {
        const active = Number(btn.dataset.exportScale) === scale;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-pressed', String(active));
      });
    }

    function computeBaseSize() {
      if (!stage) return;
      const rect = stage.getBoundingClientRect();
      const available = Math.min(rect.width - 28, rect.height - 28);
      if (available <= 0) return;
      // Múltiplo de 32 para que cada píxel del lienzo tenga el mismo tamaño exacto en pantalla
      const snapped = Math.floor(available / GRID_SIZE) * GRID_SIZE;
      state.baseSize = Math.max(160, snapped);
    }

    function clampPan() {
      if (state.zoom <= MIN_ZOOM) {
        state.panX = 0;
        state.panY = 0;
        return;
      }
      const rect = stage.getBoundingClientRect();
      const frameSize = state.baseSize * state.zoom;
      const maxX = Math.max(0, (frameSize - rect.width) / 2 + 24);
      const maxY = Math.max(0, (frameSize - rect.height) / 2 + 24);
      state.panX = Math.max(-maxX, Math.min(maxX, state.panX));
      state.panY = Math.max(-maxY, Math.min(maxY, state.panY));
    }

    function applyViewportTransform() {
      const frameSize = state.baseSize * state.zoom;
      clampPan();
      canvasFrame.style.width = `${frameSize}px`;
      canvasFrame.style.height = `${frameSize}px`;
      canvasFrame.style.transform = `translate(${state.panX}px, ${state.panY}px)`;
    }

    function formatZoom(zoom) {
      const rounded = Math.round(zoom * 10) / 10;
      return Number.isInteger(rounded) ? `${rounded}x` : `${rounded.toFixed(1)}x`;
    }

    function updateZoomUI() {
      zoomButtons.forEach(btn => {
        const active = Math.abs(state.zoom - Number(btn.dataset.editorZoom)) < ZOOM_EPSILON;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-pressed', String(active));
      });
      if (zoomPill) {
        const zoomed = state.zoom > MIN_ZOOM;
        zoomPill.hidden = !zoomed;
        if (zoomed) {
          zoomPill.textContent = `${formatZoom(state.zoom)} · Ajustar`;
        }
      }
    }

    function setZoomAtPoint(nextZoom, anchorX = null, anchorY = null) {
      const prevZoom = state.zoom;
      let clamped = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, nextZoom));
      if (clamped < prevZoom && clamped < MIN_ZOOM + ZOOM_EPSILON) {
        clamped = MIN_ZOOM;
      }

      if (clamped === MIN_ZOOM) {
        state.zoom = MIN_ZOOM;
        state.panX = 0;
        state.panY = 0;
      } else if (prevZoom > 0 && Math.abs(clamped - prevZoom) > 1e-6) {
        const ratio = clamped / prevZoom;
        const rect = stage.getBoundingClientRect();
        const stageCenterX = rect.left + rect.width / 2;
        const stageCenterY = rect.top + rect.height / 2;
        const relX = (anchorX === null ? stageCenterX : anchorX) - stageCenterX;
        const relY = (anchorY === null ? stageCenterY : anchorY) - stageCenterY;
        state.panX = relX - (relX - state.panX) * ratio;
        state.panY = relY - (relY - state.panY) * ratio;
        state.zoom = clamped;
      } else {
        state.zoom = clamped;
      }

      updateZoomUI();
      applyViewportTransform();
    }

    function setZoom(zoom) {
      setZoomAtPoint(zoom, null, null);
    }

    function renderPalette() {
      paletteGrid.innerHTML = '';
      state.palette.forEach(hex => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'editor-swatch';
        btn.dataset.color = hex;
        btn.style.backgroundColor = hex;
        btn.title = hex.toUpperCase();
        btn.setAttribute('aria-label', `Color ${hex.toUpperCase()}`);
        btn.setAttribute('aria-pressed', 'false');
        btn.addEventListener('click', () => {
          setActiveColor(hex);
          if (state.tool === 'eraser' || state.tool === 'eyedropper') {
            setTool('pencil');
          }
        });
        paletteGrid.appendChild(btn);
      });
    }

    function pixelFromClientPoint(clientX, clientY) {
      const rect = canvas.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return null;
      const x = Math.floor(((clientX - rect.left) / rect.width) * GRID_SIZE);
      const y = Math.floor(((clientY - rect.top) / rect.height) * GRID_SIZE);
      if (x < 0 || x >= GRID_SIZE || y < 0 || y >= GRID_SIZE) return null;
      return { x, y };
    }

    function twoPointerMetrics() {
      const pts = Array.from(activePointers.values());
      const dx = pts[1].x - pts[0].x;
      const dy = pts[1].y - pts[0].y;
      return {
        midX: (pts[0].x + pts[1].x) / 2,
        midY: (pts[0].y + pts[1].y) / 2,
        dist: Math.hypot(dx, dy)
      };
    }

    function cancelOngoingStroke() {
      if (!isDrawing) return;
      if (strokeChanged && strokeBeforeSnapshot) {
        state.pixels = strokeBeforeSnapshot.slice();
        renderCanvas();
      }
      isDrawing = false;
      drawPointerId = null;
      strokeChanged = false;
      strokeBeforeSnapshot = null;
      lastPixelX = -1;
      lastPixelY = -1;
    }

    function runInstantTool(tool, pt) {
      if (tool === 'eyedropper') {
        pickColorAt(pt.x, pt.y);
      } else if (tool === 'fill') {
        const fillColor = state.activeColor;
        if (fillColor && floodFill(pt.x, pt.y, fillColor)) {
          pushHistory();
          saveDraft();
        }
      }
    }

    function handlePointerDown(e) {
      if (!state.open) return;
      // Solo botón principal, botón derecho (borrar en ratón) o botón central (mover con zoom)
      if (e.pointerType === 'mouse' && e.button !== 0 && e.button !== 1 && e.button !== 2) return;

      e.preventDefault();
      if (stage.setPointerCapture) {
        try {
          stage.setPointerCapture(e.pointerId);
        } catch (err) {
          // Algunos navegadores no permiten capturar si el puntero no es activo
        }
      }

      activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

      // Botón central en escritorio: desplazar cuando hay zoom
      if (e.pointerType === 'mouse' && e.button === 1) {
        if (state.zoom > MIN_ZOOM) {
          isPanning = true;
          panPointerId = e.pointerId;
          panLastMidX = e.clientX;
          panLastMidY = e.clientY;
        }
        return;
      }

      // Dos dedos en táctil: pellizco (zoom continuo) + desplazamiento simultáneo
      if (activePointers.size >= 2) {
        hadMultiTouch = true;
        cancelOngoingStroke();
        pendingTap = null;
        isPinchPanning = true;
        panPointerId = null;
        const metrics = twoPointerMetrics();
        panLastMidX = metrics.midX;
        panLastMidY = metrics.midY;
        pinchLastDist = metrics.dist;
        return;
      }

      if (hadMultiTouch) return;

      const pt = pixelFromClientPoint(e.clientX, e.clientY);
      if (!pt) return;

      let effectiveTool = state.tool;
      if (e.pointerType === 'mouse' && e.button === 2) {
        effectiveTool = 'eraser';
      } else if (e.altKey) {
        effectiveTool = 'eyedropper';
      }

      if (effectiveTool === 'eyedropper' || effectiveTool === 'fill') {
        if (e.pointerType === 'mouse') {
          runInstantTool(effectiveTool, pt);
        } else {
          // En táctil, esperar a soltar un toque simple para no disparar al iniciar un pellizco
          pendingTap = {
            pointerId: e.pointerId,
            tool: effectiveTool,
            startX: e.clientX,
            startY: e.clientY,
            pixel: pt
          };
        }
        return;
      }

      // Lápiz o borrador
      isDrawing = true;
      drawPointerId = e.pointerId;
      strokeTool = effectiveTool;
      strokeBeforeSnapshot = state.pixels.slice();
      strokeChanged = false;
      lastPixelX = pt.x;
      lastPixelY = pt.y;

      const color = strokeTool === 'eraser' ? null : state.activeColor;
      if (plotWithMirror(pt.x, pt.y, color)) {
        strokeChanged = true;
      }
    }

    function handlePointerMove(e) {
      if (!state.open) return;

      const hoverPt = pixelFromClientPoint(e.clientX, e.clientY);
      if (coordsEl) {
        coordsEl.textContent = hoverPt ? `${hoverPt.x + 1}, ${hoverPt.y + 1}` : '—';
      }

      if (activePointers.has(e.pointerId)) {
        activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      }

      if (isPinchPanning && activePointers.size >= 2) {
        e.preventDefault();
        const metrics = twoPointerMetrics();
        state.panX += metrics.midX - panLastMidX;
        state.panY += metrics.midY - panLastMidY;
        if (pinchLastDist > 8 && metrics.dist > 8) {
          setZoomAtPoint(state.zoom * (metrics.dist / pinchLastDist), metrics.midX, metrics.midY);
        } else {
          applyViewportTransform();
        }
        panLastMidX = metrics.midX;
        panLastMidY = metrics.midY;
        pinchLastDist = metrics.dist;
        return;
      }

      if (isPanning && panPointerId !== null && e.pointerId === panPointerId) {
        e.preventDefault();
        state.panX += e.clientX - panLastMidX;
        state.panY += e.clientY - panLastMidY;
        panLastMidX = e.clientX;
        panLastMidY = e.clientY;
        applyViewportTransform();
        return;
      }

      if (pendingTap && e.pointerId === pendingTap.pointerId) {
        if (Math.hypot(e.clientX - pendingTap.startX, e.clientY - pendingTap.startY) > TAP_MOVE_TOLERANCE) {
          pendingTap = null;
        }
        return;
      }

      if (!isDrawing || e.pointerId !== drawPointerId) return;
      e.preventDefault();

      const pt = hoverPt;
      if (!pt) return;
      if (pt.x === lastPixelX && pt.y === lastPixelY) return;

      const color = strokeTool === 'eraser' ? null : state.activeColor;
      if (drawLine(lastPixelX, lastPixelY, pt.x, pt.y, color)) {
        strokeChanged = true;
      }
      lastPixelX = pt.x;
      lastPixelY = pt.y;
    }

    function handlePointerEnd(e, cancelled = false) {
      activePointers.delete(e.pointerId);

      if (isPinchPanning) {
        if (activePointers.size < 2) {
          isPinchPanning = false;
          pinchLastDist = 0;
          if (state.zoom < MIN_ZOOM + ZOOM_EPSILON) {
            setZoom(MIN_ZOOM);
          }
        } else {
          const metrics = twoPointerMetrics();
          panLastMidX = metrics.midX;
          panLastMidY = metrics.midY;
          pinchLastDist = metrics.dist;
        }
      }

      if (isPanning && panPointerId === e.pointerId) {
        isPanning = false;
        panPointerId = null;
      }

      if (pendingTap && e.pointerId === pendingTap.pointerId) {
        const tap = pendingTap;
        pendingTap = null;
        if (!cancelled && !hadMultiTouch) {
          runInstantTool(tap.tool, tap.pixel);
        }
      }

      if (isDrawing && e.pointerId === drawPointerId) {
        if (cancelled) {
          cancelOngoingStroke();
        } else {
          const changed = strokeChanged;
          isDrawing = false;
          drawPointerId = null;
          strokeChanged = false;
          strokeBeforeSnapshot = null;
          lastPixelX = -1;
          lastPixelY = -1;
          if (changed) {
            pushHistory();
            saveDraft();
          }
        }
      }

      if (activePointers.size === 0) {
        hadMultiTouch = false;
      }
    }

    function wheelDeltaPixels(e) {
      const unit = e.deltaMode === 1 ? 16 : (e.deltaMode === 2 ? 400 : 1);
      return { dx: e.deltaX * unit, dy: e.deltaY * unit };
    }

    function handleWheel(e) {
      if (!state.open) return;
      const { dx, dy } = wheelDeltaPixels(e);
      // Pellizco en trackpad (ctrlKey) o Ctrl/Cmd+rueda: zoom centrado en el puntero
      if (e.ctrlKey || e.metaKey) {
        e.preventDefault();
        const factor = Math.max(0.5, Math.min(2, Math.exp(-dy * 0.01)));
        setZoomAtPoint(state.zoom * factor, e.clientX, e.clientY);
        return;
      }
      // Rueda / dos dedos en trackpad sin Ctrl: desplazar el lienzo cuando hay zoom
      if (state.zoom > MIN_ZOOM) {
        e.preventDefault();
        state.panX -= dx;
        state.panY -= dy;
        applyViewportTransform();
      }
    }

    // Exportación nearest-neighbor exacta a 1x / 8x / 16x
    function renderExportCanvas(scale) {
      const out = document.createElement('canvas');
      out.width = GRID_SIZE * scale;
      out.height = GRID_SIZE * scale;
      const outCtx = out.getContext('2d');
      outCtx.imageSmoothingEnabled = false;
      for (let y = 0; y < GRID_SIZE; y += 1) {
        const rowOffset = y * GRID_SIZE;
        for (let x = 0; x < GRID_SIZE; x += 1) {
          const color = state.pixels[rowOffset + x];
          if (color) {
            outCtx.fillStyle = color;
            outCtx.fillRect(x * scale, y * scale, scale, scale);
          }
        }
      }
      return out;
    }

    function exportBlob(scale) {
      const out = renderExportCanvas(scale);
      return new Promise((resolve, reject) => {
        out.toBlob(blob => {
          if (blob) resolve(blob);
          else reject(new Error('No se pudo generar el PNG'));
        }, 'image/png');
      });
    }

    async function handleDownload() {
      if (!state.challenge) return;
      try {
        const blob = await exportBlob(state.exportScale);
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = exportFilename(state.challenge, state.exportScale);
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        setStatus(`⬇️ Descargado ${link.download}`);
      } catch (err) {
        setStatus('⚠️ No se pudo descargar la imagen.', true);
      }
    }

    async function handleCopy() {
      if (!state.challenge) return;
      if (!navigator.clipboard || typeof navigator.clipboard.write !== 'function' || typeof ClipboardItem === 'undefined') {
        setStatus('⚠️ Tu navegador no permite copiar imágenes aquí; usa Descargar PNG.', true);
        return;
      }
      try {
        // Pasar la promesa del Blob dentro de ClipboardItem mantiene el gesto de usuario en Safari/iOS
        const item = new ClipboardItem({ 'image/png': exportBlob(state.exportScale) });
        await navigator.clipboard.write([item]);
        const size = GRID_SIZE * state.exportScale;
        setStatus(`📋 Imagen copiada (${size}×${size} px)`);
      } catch (err) {
        setStatus('⚠️ No se pudo copiar en este navegador; usa Descargar PNG.', true);
      }
    }

    function handleClear() {
      if (!state.pixels.some(Boolean)) return;
      if (!window.confirm('¿Limpiar todo el lienzo? Podrás recuperarlo con Deshacer.')) return;
      state.pixels.fill(null);
      renderCanvas();
      pushHistory();
      saveDraft();
      setStatus('🧹 Lienzo limpiado');
    }

    function handleKeyDown(e) {
      if (!state.open) return;
      // Si hay un diálogo encima (p. ej. la hoja de Participa) o el foco está en un campo de texto, no interceptar
      const participationSheet = document.getElementById('participation-sheet');
      if (participationSheet && participationSheet.open) return;
      const tag = document.activeElement && document.activeElement.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

      if (e.key === 'Escape') {
        e.preventDefault();
        close(true);
        return;
      }

      const mod = e.ctrlKey || e.metaKey;
      const key = e.key.toLowerCase();

      if (mod && key === 'z') {
        e.preventDefault();
        if (e.shiftKey) redo();
        else undo();
        return;
      }
      if (mod && key === 'y') {
        e.preventDefault();
        redo();
        return;
      }
      if (mod || e.altKey) return;

      if (key === 'b' || key === 'p') {
        e.preventDefault();
        setTool('pencil');
      } else if (key === 'e') {
        e.preventDefault();
        setTool('eraser');
      } else if (key === 'g') {
        e.preventDefault();
        setTool('fill');
      } else if (key === 'i') {
        e.preventDefault();
        setTool('eyedropper');
      } else if (key === 'm') {
        e.preventDefault();
        setMirror(!state.mirrorX);
      }
    }

    function open(challenge, trigger = null) {
      const rawColors = (challenge && challenge.palette && challenge.palette.colors) || [];
      const uniqueColors = [];
      const seen = new Set();
      rawColors.forEach(c => {
        const hex = normalizeHex(c);
        if (hex && !seen.has(hex)) {
          seen.add(hex);
          uniqueColors.push(hex);
        }
      });
      if (uniqueColors.length === 0) return false;

      state.challenge = challenge;
      state.trigger = trigger;
      state.palette = uniqueColors;
      state.open = true;
      activePointers.clear();
      isDrawing = false;
      isPanning = false;
      isPinchPanning = false;
      panPointerId = null;
      pinchLastDist = 0;
      pendingTap = null;
      hadMultiTouch = false;

      // Metadatos del Reto en la cabecera
      weekBadge.textContent = `${challenge.week.toUpperCase()} · ${challenge.year}` +
        (challenge.extra ? ` · Extra ${challenge.extra}` : '');
      themeLabel.textContent = challenge.theme || 'Libre';
      paletteNameEl.textContent = challenge.palette?.name || 'Paleta del Reto';
      paletteCountEl.textContent = `${uniqueColors.length} colores`;

      // Cargar borrador si existe o empezar limpio
      const draft = readDraft(challenge, seen);
      state.pixels = draft || new Array(PIXEL_COUNT).fill(null);
      resetHistory();
      renderPalette();
      renderChecker();
      setActiveColor(uniqueColors[0]);
      setTool('pencil');
      setBackground(state.bg);
      setGrid(state.showGrid);
      setMirror(state.mirrorX);
      setExportScale(state.exportScale);
      renderCanvas();

      overlay.classList.add('open');
      overlay.setAttribute('aria-hidden', 'false');
      document.body.classList.add('editor-open');

      requestAnimationFrame(() => {
        computeBaseSize();
        setZoom(1);
        closeBtn.focus();
      });

      if (draft) {
        setStatus('💾 Borrador recuperado automáticamente');
      } else {
        setStatus('');
      }
      return true;
    }

    function close(notify = true) {
      if (!state.open) return;
      state.open = false;
      activePointers.clear();
      isDrawing = false;
      isPanning = false;
      isPinchPanning = false;
      panPointerId = null;
      pinchLastDist = 0;
      pendingTap = null;
      hadMultiTouch = false;

      overlay.classList.remove('open');
      overlay.setAttribute('aria-hidden', 'true');
      document.body.classList.remove('editor-open');

      const trigger = state.trigger;
      state.trigger = null;
      if (trigger && trigger.isConnected) {
        trigger.focus();
      }
      if (notify) onClose();
    }

    // Inicialización visual de la cuadrícula y del damero 1:1
    buildGridOverlay();
    renderChecker();
    if (typeof MutationObserver !== 'undefined') {
      const appearanceObserver = new MutationObserver(() => renderChecker());
      appearanceObserver.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ['data-appearance']
      });
    }

    // Eventos de la interfaz
    closeBtn.addEventListener('click', () => close(true));
    toolButtons.forEach(btn => btn.addEventListener('click', () => setTool(btn.dataset.tool)));
    undoBtn.addEventListener('click', undo);
    redoBtn.addEventListener('click', redo);
    mirrorBtn.addEventListener('click', () => setMirror(!state.mirrorX));
    gridBtn.addEventListener('click', () => setGrid(!state.showGrid));
    clearBtn.addEventListener('click', handleClear);

    bgButtons.forEach(btn => btn.addEventListener('click', () => setBackground(btn.dataset.editorBg)));
    zoomButtons.forEach(btn => btn.addEventListener('click', () => setZoom(Number(btn.dataset.editorZoom))));
    scaleButtons.forEach(btn => btn.addEventListener('click', () => setExportScale(Number(btn.dataset.exportScale))));
    if (zoomPill) {
      zoomPill.addEventListener('pointerdown', e => e.stopPropagation());
      zoomPill.addEventListener('pointermove', e => e.stopPropagation());
      zoomPill.addEventListener('pointerup', e => e.stopPropagation());
      zoomPill.addEventListener('wheel', e => e.stopPropagation());
      zoomPill.addEventListener('click', () => setZoom(MIN_ZOOM));
    }

    downloadBtn.addEventListener('click', handleDownload);
    copyBtn.addEventListener('click', handleCopy);
    participateBtn.addEventListener('click', () => {
      if (state.challenge) onParticipate(state.challenge, participateBtn);
    });

    // Eventos de dibujo y navegación táctil/escritorio en el escenario del lienzo
    stage.addEventListener('pointerdown', handlePointerDown);
    stage.addEventListener('pointermove', handlePointerMove);
    stage.addEventListener('pointerup', e => handlePointerEnd(e, false));
    stage.addEventListener('pointercancel', e => handlePointerEnd(e, true));
    stage.addEventListener('wheel', handleWheel, { passive: false });
    stage.addEventListener('gesturestart', e => e.preventDefault(), { passive: false });
    stage.addEventListener('gesturechange', e => e.preventDefault(), { passive: false });
    stage.addEventListener('pointerleave', () => {
      if (coordsEl && !isDrawing) coordsEl.textContent = '—';
    });
    canvasFrame.addEventListener('contextmenu', e => e.preventDefault());

    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('resize', () => {
      if (!state.open) return;
      computeBaseSize();
      applyViewportTransform();
    });

    return {
      open,
      close,
      isOpen: () => state.open,
      currentChallenge: () => state.challenge
    };
  }

  window.PixelArtEditor = { init };
})();
