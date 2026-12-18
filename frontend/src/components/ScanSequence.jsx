import { useEffect, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, Circle } from './icons';
import { api, errorMessage } from '../services/api';
import { Spinner } from './ui';

export const STAGE_LABELS = [
  ['uploading', 'Uploading image'],
  ['preprocessing', 'Preprocessing image'],
  ['features', 'Extracting image features'],
  ['detection', 'Detecting suspicious regions'],
  ['heatmap', 'Generating heatmap'],
  ['report', 'Preparing forensic report'],
];

const STAGE_HINTS = {
  uploading: 'Sending the file to the analysis server',
  preprocessing: 'Decoding, resizing and converting colour spaces',
  features: 'ORB keypoints, ELA image, noise and texture features',
  detection: 'Matching, RANSAC and block-wise inconsistency scoring',
  heatmap: 'Fusing clues into the heat-map, mask and regions',
  report: 'Writing the PDF forensic report',
};

/**
 * Visual stepper. ``stages`` is [{key,label,state}] where state is done|active|pending.
 * Every state comes from the backend (or, for the upload stage, from the real upload progress).
 */
export function ScanSequence({ stages, previewUrl, uploadPercent, error, elapsed }) {
  const done = stages.filter((s) => s.state === 'done').length;
  const pct = Math.round((done / stages.length) * 100);
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <div className="glass relative overflow-hidden p-3">
        <div className="relative aspect-[4/3] overflow-hidden rounded-xl bg-canvas/70 grid-bg">
          {previewUrl ? (
            <img src={previewUrl} alt="Image being analysed" className="h-full w-full object-contain" />
          ) : (
            <div className="flex h-full items-center justify-center text-mute">Preparing image…</div>
          )}
          {!error && (
            <div className="pointer-events-none absolute inset-x-0 animate-scan">
              <div className="h-px w-full bg-cyan-300 shadow-[0_0_16px_4px_rgba(34,211,238,0.85)]" />
              <div className="h-14 w-full bg-gradient-to-b from-cyan-300/25 to-transparent" />
            </div>
          )}
          {['left-2 top-2 border-l-2 border-t-2', 'right-2 top-2 border-r-2 border-t-2', 'left-2 bottom-2 border-b-2 border-l-2', 'right-2 bottom-2 border-b-2 border-r-2'].map((c) => (
            <span key={c} className={`absolute h-6 w-6 border-cyan-300/80 ${c}`} />
          ))}
        </div>
        <div className="mt-3 flex items-center justify-between px-1 font-mono text-xs text-mute">
          <span>{error ? 'ANALYSIS STOPPED' : 'SCANNING…'}</span>
          {elapsed != null && <span>{elapsed.toFixed(1)} s</span>}
        </div>
      </div>

      <div className="glass p-6">
        <div className="mb-5 flex items-center justify-between">
          <h2 className="font-display text-lg font-semibold text-ink">Forensic pipeline</h2>
          <span className="font-mono text-sm text-cyan-300">{pct}%</span>
        </div>
        <div className="mb-6 h-1.5 overflow-hidden rounded-full bg-line/60">
          <div className="h-full rounded-full bg-gradient-to-r from-cyan-300 via-electric to-violet-500 transition-all duration-500" style={{ width: `${pct}%` }} />
        </div>
        <ol className="space-y-1.5">
          {stages.map((s) => (
            <li key={s.key} className={`flex items-center gap-3.5 rounded-xl px-3 py-2.5 transition ${s.state === 'active' ? (error ? 'bg-rose-500/10 ring-1 ring-rose-400/30' : 'bg-electric/10 ring-1 ring-electric/30') : ''}`}>
              <span className="flex h-7 w-7 items-center justify-center">
                {s.state === 'done' && <CheckCircle2 className="h-6 w-6 text-emerald-400" />}
                {s.state === 'active' && (error ? <AlertTriangle className="h-6 w-6 text-rose-400" /> : <Spinner className="h-6 w-6 text-cyan-300" />)}
                {s.state === 'pending' && <Circle className="h-5 w-5 text-line" />}
              </span>
              <div className="min-w-0 flex-1">
                <p className={`text-sm font-semibold ${s.state === 'pending' ? 'text-mute' : 'text-ink'}`}>{s.label}</p>
                {s.state === 'active' && (
                  <p className="text-xs text-mute">
                    {s.key === 'uploading' && uploadPercent != null ? `${uploadPercent}% uploaded` : STAGE_HINTS[s.key]}
                  </p>
                )}
              </div>
            </li>
          ))}
        </ol>
        {error && <p className="mt-4 rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-200">{error}</p>}
      </div>
    </div>
  );
}

/** Builds a local stage list while the upload itself is in progress. */
export function uploadStages(state = 'active') {
  return STAGE_LABELS.map(([key, label], i) => ({ key, label, state: i === 0 ? state : 'pending' }));
}

/** Polls the backend for the real processing stage of an investigation. */
export function useAnalysisStatus(investigationId, { onCompleted } = {}) {
  const [status, setStatus] = useState(null);
  const [error, setError] = useState(null);
  const [elapsed, setElapsed] = useState(0);
  const callback = useRef(onCompleted);
  callback.current = onCompleted;

  useEffect(() => {
    if (!investigationId) return undefined;
    let stopped = false;
    let timer;
    let misses = 0;
    const started = Date.now();
    const tick = async () => {
      try {
        const s = await api.status(investigationId);
        if (stopped) return;
        misses = 0;
        setStatus(s);
        setElapsed((Date.now() - started) / 1000);
        if (s.status === 'completed') {
          callback.current && callback.current(s);
          return;
        }
        if (s.status === 'failed') {
          setError(s.error || 'The analysis failed.');
          return;
        }
      } catch (err) {
        misses += 1;
        if (misses >= 6) {
          setError(errorMessage(err));
          return;
        }
      }
      timer = setTimeout(tick, 350);
    };
    tick();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [investigationId]);

  return { status, error, elapsed };
}
