export function formatBytes(bytes) {
  if (bytes == null) return 'Not available';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatDateTime(iso) {
  if (!iso) return 'Not available';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return 'Not available';
  return d.toLocaleString(undefined, { year: 'numeric', month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit' });
}

export function formatDuration(seconds) {
  if (seconds == null) return 'Not available';
  if (seconds < 1) return `${Math.round(seconds * 1000)} ms`;
  return `${seconds.toFixed(2)} s`;
}

export const orNA = (v) => (v === null || v === undefined || v === '' ? 'Not available' : String(v));

export const ANALYSIS_TYPES = [
  { key: 'full', label: 'Full forensic analysis', short: 'Full', icon: 'layers', blurb: 'Copy-move, splicing and object-removal clues together.' },
  { key: 'copy_move', label: 'Copy-move analysis', short: 'Copy-move', icon: 'copy', blurb: 'ORB keypoints, Lowe ratio test, RANSAC and dense verification.' },
  { key: 'splicing', label: 'Splicing analysis', short: 'Splicing', icon: 'scissors', blurb: 'ELA, noise, illumination, edge/texture and local-feature clues.' },
  { key: 'object_removal', label: 'Object-removal analysis', short: 'Object removal', icon: 'eraser', blurb: 'Texture, edge, noise, frequency and residual inconsistencies.' },
];

export const typeLabel = (key) => ANALYSIS_TYPES.find((t) => t.key === key)?.label || key || 'Not available';

// Full class names are written out so Tailwind can see them.
export const ASSESSMENTS = {
  suspicious: {
    label: 'Suspicious indicators detected',
    short: 'Suspicious',
    badge: 'bg-rose-500/15 text-rose-300 border-rose-400/30',
    dot: 'bg-rose-400',
    text: 'text-rose-300',
    stroke: '#fb7185',
    panel: 'border-rose-400/30 bg-rose-500/10',
  },
  inconclusive: {
    label: 'Inconclusive',
    short: 'Inconclusive',
    badge: 'bg-amber-400/15 text-amber-300 border-amber-300/30',
    dot: 'bg-amber-300',
    text: 'text-amber-300',
    stroke: '#fbbf24',
    panel: 'border-amber-300/30 bg-amber-400/10',
  },
  no_evidence: {
    label: 'No significant evidence detected',
    short: 'No evidence',
    badge: 'bg-emerald-400/15 text-emerald-300 border-emerald-300/30',
    dot: 'bg-emerald-400',
    text: 'text-emerald-300',
    stroke: '#34d399',
    panel: 'border-emerald-300/30 bg-emerald-400/10',
  },
};

export const STATUS_META = {
  uploaded: { label: 'Uploaded', badge: 'bg-slate-400/15 text-slate-300 border-slate-300/30' },
  processing: { label: 'Processing', badge: 'bg-sky-400/15 text-sky-300 border-sky-300/30' },
  failed: { label: 'Failed', badge: 'bg-rose-500/15 text-rose-300 border-rose-400/30' },
  completed: { label: 'Completed', badge: 'bg-emerald-400/15 text-emerald-300 border-emerald-300/30' },
};

export const CATEGORY_COLORS = {
  copy_move: '#22d3ee',
  splicing: '#8b5cf6',
  object_removal: '#f472b6',
  none: '#34d399',
};

export const REGION_COLORS = ['#22d3ee', '#a78bfa', '#f472b6', '#fbbf24', '#34d399', '#60a5fa'];
