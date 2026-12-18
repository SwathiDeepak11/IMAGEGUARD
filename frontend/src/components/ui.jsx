import { useEffect } from 'react';
import { AlertTriangle, Loader2, X } from './icons';
import { ASSESSMENTS, STATUS_META } from '../services/format';

export function Spinner({ className = 'h-5 w-5' }) {
  return <Loader2 className={`animate-spin ${className}`} />;
}

export function PageHeader({ eyebrow, title, subtitle, actions }) {
  return (
    <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {eyebrow && <p className="mb-1 font-mono text-xs uppercase tracking-[0.22em] text-cyan-300/80">{eyebrow}</p>}
        <h1 className="font-display text-3xl font-semibold tracking-tight text-ink sm:text-4xl">{title}</h1>
        {subtitle && <p className="mt-2 max-w-2xl text-sm leading-relaxed text-mute sm:text-base">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Card({ title, icon: Icon, action, children, className = '', pad = 'p-5' }) {
  return (
    <section className={`glass ${pad} ${className}`}>
      {(title || action) && (
        <header className="mb-4 flex items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 font-display text-base font-semibold text-ink">
            {Icon && <Icon className="text-cyan-300" size={18} />}
            {title}
          </h2>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function StatCard({ label, value, hint, icon: Icon, accent = 'text-cyan-300', loading }) {
  return (
    <div className="glass relative overflow-hidden p-5">
      <div className="absolute -right-6 -top-6 h-24 w-24 rounded-full bg-gradient-to-br from-cyan-400/15 to-violet-500/10 blur-2xl" />
      <div className="flex items-start justify-between">
        <p className="text-xs font-semibold uppercase tracking-wider text-mute">{label}</p>
        {Icon && <Icon className={`h-5 w-5 ${accent}`} />}
      </div>
      {loading ? (
        <div className="skeleton mt-3 h-9 w-24" />
      ) : (
        <p className="mt-2 font-display text-4xl font-semibold tracking-tight text-ink">{value}</p>
      )}
      {hint && <p className="mt-1 text-xs text-mute">{hint}</p>}
    </div>
  );
}

export function AssessmentBadge({ assessment, size = 'md' }) {
  const meta = ASSESSMENTS[assessment];
  if (!meta) return <span className="chip border-line/60 text-mute">Not assessed</span>;
  return (
    <span className={`chip ${meta.badge} ${size === 'lg' ? 'px-3.5 py-1.5 text-sm' : ''}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${meta.dot}`} />
      {size === 'lg' ? meta.label : meta.short}
    </span>
  );
}

export function StatusBadge({ status }) {
  const meta = STATUS_META[status] || STATUS_META.uploaded;
  return <span className={`chip ${meta.badge}`}>{meta.label}</span>;
}

export function EmptyState({ icon: Icon, title, message, action }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-line/70 bg-surface/40 px-6 py-14 text-center">
      {Icon && (
        <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-400/15 to-violet-500/15 ring-1 ring-line">
          <Icon className="h-7 w-7 text-cyan-300" />
        </div>
      )}
      <h3 className="font-display text-lg font-semibold text-ink">{title}</h3>
      {message && <p className="mt-1.5 max-w-md text-sm text-mute">{message}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorPanel({ title = 'Something went wrong', message, onRetry }) {
  return (
    <div className="flex flex-col items-start gap-3 rounded-2xl border border-rose-400/30 bg-rose-500/10 p-5">
      <div className="flex items-center gap-2 text-rose-300">
        <AlertTriangle className="h-5 w-5" />
        <h3 className="font-display font-semibold">{title}</h3>
      </div>
      <p className="text-sm text-rose-100/80">{message}</p>
      {onRetry && (
        <button className="btn-ghost btn-sm" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function ConfirmDialog({ open, title, message, confirmLabel = 'Delete', danger = true, busy, onConfirm, onCancel }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => e.key === 'Escape' && onCancel();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onCancel]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[90] flex items-center justify-center p-4" role="dialog" aria-modal="true">
      <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" onClick={onCancel} />
      <div className="glass relative w-full max-w-md animate-fade-up p-6">
        <button onClick={onCancel} className="absolute right-4 top-4 text-mute hover:text-ink" aria-label="Close">
          <X className="h-5 w-5" />
        </button>
        <div className={`mb-4 flex h-11 w-11 items-center justify-center rounded-xl ${danger ? 'bg-rose-500/15 text-rose-300' : 'bg-cyan-400/15 text-cyan-300'}`}>
          <AlertTriangle className="h-5 w-5" />
        </div>
        <h3 className="font-display text-xl font-semibold text-ink">{title}</h3>
        <p className="mt-2 text-sm leading-relaxed text-mute">{message}</p>
        <div className="mt-6 flex justify-end gap-2">
          <button className="btn-ghost" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button className={danger ? 'btn-danger' : 'btn-primary'} onClick={onConfirm} disabled={busy}>
            {busy && <Spinner className="h-4 w-4" />}
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

export function ScoreGauge({ score, assessment, size = 150 }) {
  const meta = ASSESSMENTS[assessment] || ASSESSMENTS.inconclusive;
  const value = Math.max(0, Math.min(100, Number(score) || 0));
  const r = 54;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - value / 100);
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg viewBox="0 0 140 140" className="h-full w-full -rotate-90">
        <circle cx="70" cy="70" r={r} fill="none" stroke="rgb(var(--c-line) / 0.6)" strokeWidth="10" />
        <circle
          cx="70"
          cy="70"
          r={r}
          fill="none"
          stroke={meta.stroke}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={offset}
          style={{ transition: 'stroke-dashoffset 1s ease-out', filter: `drop-shadow(0 0 8px ${meta.stroke}88)` }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-display text-4xl font-semibold text-ink">{Math.round(value)}</span>
        <span className="text-[10px] font-semibold uppercase tracking-widest text-mute">of 100</span>
      </div>
    </div>
  );
}

export function Disclaimer({ className = '' }) {
  return (
    <div className={`flex gap-3 rounded-xl border border-amber-300/30 bg-amber-400/10 p-4 text-sm text-amber-100/90 ${className}`}>
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-300" />
      <p>
        <strong className="text-amber-200">An authentic-looking result does not establish that an image is genuine.</strong> Scores are
        algorithmic estimates from heuristic forensic clues, not proven probabilities, and a suspicious result is not proof of forgery.
      </p>
    </div>
  );
}
