import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Columns2, Eye, Layers, RotateCcw, SplitSquareHorizontal, ZoomIn, ZoomOut, Flame, Square } from './icons';
import { assetUrl } from '../services/api';
import { REGION_COLORS } from '../services/format';
import { Spinner } from './ui';

const MODES = [
  { key: 'original', label: 'Original', icon: Eye },
  { key: 'heatmap', label: 'Heatmap', icon: Flame },
  { key: 'mask', label: 'Mask', icon: Square },
  { key: 'overlay', label: 'Overlay', icon: Layers },
  { key: 'split', label: 'Split', icon: SplitSquareHorizontal },
  { key: 'side', label: 'Side by side', icon: Columns2 },
];

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('The image could not be loaded.'));
    img.src = src;
  });
}

function toCanvas(img) {
  const c = document.createElement('canvas');
  c.width = img.naturalWidth;
  c.height = img.naturalHeight;
  c.getContext('2d', { willReadFrequently: true }).drawImage(img, 0, 0);
  return c;
}

/** Threshold the grey heat image, then drop connected components smaller than 0.15 % of the image
 *  (the same rule the backend uses for mask.png). */
function computeMask(heat, w, h, threshold) {
  const n = w * h;
  const thr = Math.round(threshold * 255);
  const labels = new Uint8Array(n);
  const queue = new Int32Array(n);
  const out = new Uint8Array(n);
  const minArea = Math.max(16, Math.round(0.0015 * n));
  let regions = 0;
  let covered = 0;
  for (let i = 0; i < n; i++) {
    if (labels[i] || heat[i] < thr) continue;
    let head = 0;
    let tail = 0;
    queue[tail++] = i;
    labels[i] = 1;
    while (head < tail) {
      const p = queue[head++];
      const x = p % w;
      const y = (p - x) / w;
      for (let dy = -1; dy <= 1; dy++) {
        const yy = y + dy;
        if (yy < 0 || yy >= h) continue;
        for (let dx = -1; dx <= 1; dx++) {
          const xx = x + dx;
          if (xx < 0 || xx >= w) continue;
          const q = yy * w + xx;
          if (!labels[q] && heat[q] >= thr) {
            labels[q] = 1;
            queue[tail++] = q;
          }
        }
      }
    }
    if (tail >= minArea) {
      regions += 1;
      covered += tail;
      for (let k = 0; k < tail; k++) out[queue[k]] = 1;
    }
  }
  return { mask: out, regions, percent: (100 * covered) / n };
}

function buildOverlay(scene, mask, opacity) {
  const { w, h, originalData, heat } = scene;
  const img = new ImageData(new Uint8ClampedArray(originalData.data), w, h);
  const d = img.data;
  for (let i = 0, j = 0; i < w * h; i++, j += 4) {
    if (!mask[i]) continue;
    const t = clamp((heat[i] / 255 - 0.3) / 0.7, 0, 1);
    const r = 150 + 85 * t;
    const g = 40;
    const b = 170 - 120 * t;
    d[j] = d[j] * (1 - opacity) + r * opacity;
    d[j + 1] = d[j + 1] * (1 - opacity) + g * opacity;
    d[j + 2] = d[j + 2] * (1 - opacity) + b * opacity;
  }
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  c.getContext('2d').putImageData(img, 0, 0);
  return c;
}

function buildMaskCanvas(scene, mask) {
  const { w, h } = scene;
  const img = new ImageData(w, h);
  const d = img.data;
  for (let i = 0, j = 0; i < w * h; i++, j += 4) {
    const on = mask[i] === 1;
    d[j] = on ? 244 : 9;
    d[j + 1] = on ? 244 : 13;
    d[j + 2] = on ? 250 : 26;
    d[j + 3] = 255;
  }
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  c.getContext('2d').putImageData(img, 0, 0);
  return c;
}

function drawRegions(ctx, regions, w, highlightId) {
  const base = Math.max(2, w / 380);
  ctx.save();
  ctx.font = `600 ${Math.round(base * 6.5)}px "JetBrains Mono", monospace`;
  ctx.textBaseline = 'top';
  regions.forEach((r, i) => {
    const color = REGION_COLORS[i % REGION_COLORS.length];
    const { x, y, width, height } = r.bbox;
    const active = highlightId === r.id;
    ctx.lineWidth = active ? base * 2 : base;
    ctx.strokeStyle = color;
    ctx.setLineDash(active ? [] : [base * 3, base * 2]);
    ctx.strokeRect(x, y, width, height);
    const label = `#${r.id}`;
    const tw = ctx.measureText(label).width + base * 4;
    ctx.setLineDash([]);
    ctx.fillStyle = color;
    ctx.fillRect(x, Math.max(0, y - base * 8), tw, base * 8);
    ctx.fillStyle = '#05070f';
    ctx.fillText(label, x + base * 2, Math.max(0, y - base * 8) + base);
  });
  ctx.restore();
}

function Pane({ kind, scene, derived, opacity, showRegions, regions, highlightId }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || !scene) return;
    canvas.width = scene.w;
    canvas.height = scene.h;
    const ctx = canvas.getContext('2d');
    if (kind === 'original') ctx.drawImage(scene.original, 0, 0);
    else if (kind === 'heatmap') {
      ctx.drawImage(scene.original, 0, 0);
      ctx.globalAlpha = opacity;
      ctx.drawImage(scene.heatmap, 0, 0);
      ctx.globalAlpha = 1;
    } else if (kind === 'mask') ctx.drawImage(derived.maskCanvas, 0, 0);
    else ctx.drawImage(derived.overlayCanvas, 0, 0);
    if (showRegions && kind !== 'mask' && regions?.length) drawRegions(ctx, regions, scene.w, highlightId);
  }, [kind, scene, derived, opacity, showRegions, regions, highlightId]);
  return <canvas ref={ref} className="block h-auto w-full select-none" />;
}

function Tag({ children, side = 'left' }) {
  return (
    <span className={`pointer-events-none absolute top-2 ${side === 'left' ? 'left-2' : 'right-2'} rounded-md bg-black/65 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-white backdrop-blur`}>
      {children}
    </span>
  );
}

export default function ImageViewer({ originalUrl, heatUrl, heatmapUrl, regions = [], defaultThreshold = 0.5, highlightId = null }) {
  const [scene, setScene] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [mode, setMode] = useState('overlay');
  const [threshold, setThreshold] = useState(defaultThreshold);
  const [opacity, setOpacity] = useState(0.55);
  const [showRegions, setShowRegions] = useState(true);
  const [split, setSplit] = useState(50);
  const [view, setView] = useState({ z: 1, x: 0, y: 0 });
  const vpRef = useRef(null);
  const innerRef = useRef(null);
  const drag = useRef(null);

  // ---- load the three server images once -------------------------------------------------
  useEffect(() => {
    let cancelled = false;
    setScene(null);
    setLoadError(null);
    Promise.all([loadImage(assetUrl(originalUrl)), loadImage(assetUrl(heatUrl)), loadImage(assetUrl(heatmapUrl))])
      .then(([o, hImg, hm]) => {
        if (cancelled) return;
        const original = toCanvas(o);
        const w = original.width;
        const h = original.height;
        const heatCanvas = toCanvas(hImg);
        const heatRgba = heatCanvas.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, heatCanvas.width, heatCanvas.height).data;
        const heat = new Uint8Array(w * h);
        for (let i = 0; i < w * h; i++) heat[i] = heatRgba[i * 4];
        setScene({
          w,
          h,
          original,
          heat,
          heatmap: toCanvas(hm),
          originalData: original.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, w, h),
        });
      })
      .catch((e) => !cancelled && setLoadError(e.message));
    return () => {
      cancelled = true;
    };
  }, [originalUrl, heatUrl, heatmapUrl]);

  // ---- derived images (re-computed from the real heat values when the sliders move) ------------
  const maskInfo = useMemo(() => (scene ? computeMask(scene.heat, scene.w, scene.h, threshold) : null), [scene, threshold]);
  const derived = useMemo(() => {
    if (!scene || !maskInfo) return null;
    return { maskCanvas: buildMaskCanvas(scene, maskInfo.mask), overlayCanvas: buildOverlay(scene, maskInfo.mask, opacity) };
  }, [scene, maskInfo, opacity]);

  // ---- zoom / pan ------------------------------------------------------------------------
  const clampView = useCallback((v) => {
    const vp = vpRef.current;
    const inner = innerRef.current;
    if (!vp) return v;
    const w = vp.clientWidth;
    const h = inner ? inner.offsetHeight : vp.clientHeight;
    const z = clamp(v.z, 1, 8);
    return { z, x: clamp(v.x, Math.min(0, w * (1 - z)), 0), y: clamp(v.y, Math.min(0, h * (1 - z)), 0) };
  }, []);

  useEffect(() => {
    const el = vpRef.current;
    if (!el) return undefined;
    const onWheel = (e) => {
      e.preventDefault();
      const rect = el.getBoundingClientRect();
      const cx = e.clientX - rect.left;
      const cy = e.clientY - rect.top;
      setView((v) => {
        const nz = clamp(v.z * (e.deltaY < 0 ? 1.18 : 1 / 1.18), 1, 8);
        const k = nz / v.z;
        return clampView({ z: nz, x: cx - (cx - v.x) * k, y: cy - (cy - v.y) * k });
      });
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  }, [clampView, scene]);

  const zoomBy = (factor) => {
    const vp = vpRef.current;
    if (!vp) return;
    const cx = vp.clientWidth / 2;
    const cy = vp.clientHeight / 2;
    setView((v) => {
      const nz = clamp(v.z * factor, 1, 8);
      const k = nz / v.z;
      return clampView({ z: nz, x: cx - (cx - v.x) * k, y: cy - (cy - v.y) * k });
    });
  };

  const onPointerDown = (e) => {
    if (view.z <= 1 || e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { sx: e.clientX, sy: e.clientY, x: view.x, y: view.y };
  };
  const onPointerMove = (e) => {
    if (!drag.current) return;
    const d = drag.current;
    setView((v) => clampView({ ...v, x: d.x + e.clientX - d.sx, y: d.y + e.clientY - d.sy }));
  };
  const onPointerUp = () => {
    drag.current = null;
  };
  const onDoubleClick = (e) => {
    const vp = vpRef.current;
    const rect = vp.getBoundingClientRect();
    const cx = e.clientX - rect.left;
    const cy = e.clientY - rect.top;
    setView((v) => {
      if (v.z > 1) return { z: 1, x: 0, y: 0 };
      const nz = 2.5;
      return clampView({ z: nz, x: cx - cx * nz, y: cy - cy * nz });
    });
  };

  // split-view handle
  const moveSplit = (e) => {
    const rect = innerRef.current.getBoundingClientRect();
    setSplit(clamp(((e.clientX - rect.left) / rect.width) * 100, 2, 98));
  };
  const handleDown = (e) => {
    e.stopPropagation();
    e.currentTarget.setPointerCapture(e.pointerId);
    e.currentTarget.dataset.dragging = '1';
  };
  const handleMove = (e) => {
    if (e.currentTarget.dataset.dragging === '1') moveSplit(e);
  };
  const handleUp = (e) => {
    e.currentTarget.dataset.dragging = '0';
  };

  const chooseMode = (key) => {
    setMode(key);
    setOpacity(key === 'heatmap' ? 1 : 0.55);
  };
  const resetAll = () => {
    setView({ z: 1, x: 0, y: 0 });
    setThreshold(defaultThreshold);
    setOpacity(mode === 'heatmap' ? 1 : 0.55);
    setSplit(50);
  };

  const pane = (kind) => (
    <Pane kind={kind} scene={scene} derived={derived} opacity={opacity} showRegions={showRegions} regions={regions} highlightId={highlightId} />
  );

  return (
    <div className="glass overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line/50 p-3">
        <div className="flex max-w-full gap-1 overflow-x-auto" role="tablist" aria-label="Comparison view">
          {MODES.map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              role="tab"
              aria-selected={mode === key}
              onClick={() => chooseMode(key)}
              className={`flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                mode === key ? 'bg-gradient-to-r from-electric to-violet-500 text-white shadow-glow' : 'text-mute hover:bg-raised/70 hover:text-ink'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-1">
          <button className="btn-ghost btn-sm" onClick={() => zoomBy(1 / 1.4)} aria-label="Zoom out" disabled={view.z <= 1}>
            <ZoomOut className="h-4 w-4" />
          </button>
          <span className="w-12 text-center font-mono text-xs text-mute">{Math.round(view.z * 100)}%</span>
          <button className="btn-ghost btn-sm" onClick={() => zoomBy(1.4)} aria-label="Zoom in" disabled={view.z >= 8}>
            <ZoomIn className="h-4 w-4" />
          </button>
          <button className="btn-ghost btn-sm" onClick={resetAll} aria-label="Reset view">
            <RotateCcw className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div
        ref={vpRef}
        className="relative touch-none overflow-hidden bg-canvas/80"
        style={{ cursor: view.z > 1 ? 'grab' : 'zoom-in', minHeight: 200 }}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        onDoubleClick={onDoubleClick}
      >
        {!scene && !loadError && (
          <div className="flex h-72 items-center justify-center gap-2 text-mute">
            <Spinner className="h-5 w-5 text-cyan-300" /> Loading analysis images…
          </div>
        )}
        {loadError && <div className="flex h-72 items-center justify-center px-6 text-center text-rose-300">{loadError}</div>}
        {scene && derived && (
          <div ref={innerRef} style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.z})`, transformOrigin: '0 0' }} className="relative">
            {['original', 'heatmap', 'mask', 'overlay'].includes(mode) && (
              <div className="relative">
                {pane(mode)}
                <Tag>{MODES.find((m) => m.key === mode).label}</Tag>
              </div>
            )}
            {mode === 'side' && (
              <div className="grid grid-cols-2 gap-1">
                <div className="relative">
                  {pane('original')}
                  <Tag>Original</Tag>
                </div>
                <div className="relative">
                  {pane('overlay')}
                  <Tag>Analysed</Tag>
                </div>
              </div>
            )}
            {mode === 'split' && (
              <div className="relative">
                {pane('original')}
                <div className="absolute inset-0" style={{ clipPath: `inset(0 0 0 ${split}%)` }}>
                  {pane('overlay')}
                </div>
                <Tag>Original</Tag>
                <Tag side="right">Analysed</Tag>
                <div
                  className="absolute inset-y-0 z-10 w-8 -translate-x-1/2 cursor-ew-resize touch-none"
                  style={{ left: `${split}%` }}
                  onPointerDown={handleDown}
                  onPointerMove={handleMove}
                  onPointerUp={handleUp}
                  role="slider"
                  aria-label="Comparison divider"
                  aria-valuenow={Math.round(split)}
                  aria-valuemin={0}
                  aria-valuemax={100}
                >
                  <div className="absolute inset-y-0 left-1/2 w-0.5 -translate-x-1/2 bg-white shadow-[0_0_10px_rgba(255,255,255,0.8)]" />
                  <div className="absolute left-1/2 top-1/2 flex h-8 w-8 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-white text-[10px] font-bold text-slate-900 shadow-lg">
                    ⇆
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      <div className="grid gap-4 border-t border-line/50 p-4 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_auto]">
        <label className="block">
          <span className="label flex justify-between">
            <span>Threshold</span>
            <span className="font-mono normal-case text-cyan-300">{threshold.toFixed(2)}</span>
          </span>
          <input type="range" min="0.1" max="0.95" step="0.01" value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} className="range" />
        </label>
        <label className="block">
          <span className="label flex justify-between">
            <span>Opacity</span>
            <span className="font-mono normal-case text-cyan-300">{Math.round(opacity * 100)}%</span>
          </span>
          <input type="range" min="0.1" max="1" step="0.05" value={opacity} onChange={(e) => setOpacity(Number(e.target.value))} className="range" />
        </label>
        <label className="flex items-center gap-2 self-end pb-1 text-sm text-mute">
          <input type="checkbox" checked={showRegions} onChange={(e) => setShowRegions(e.target.checked)} className="h-4 w-4 accent-cyan-300" />
          Region boxes
        </label>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line/40 px-4 py-2.5 text-xs text-mute">
        <span>Scroll to zoom · drag to pan · double-click to toggle zoom</span>
        {maskInfo && (
          <span className="font-mono">
            mask @ {threshold.toFixed(2)}: {maskInfo.regions} region{maskInfo.regions === 1 ? '' : 's'}, {maskInfo.percent.toFixed(2)}% of pixels
          </span>
        )}
      </div>
    </div>
  );
}
