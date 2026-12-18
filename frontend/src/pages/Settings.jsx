import { useCallback, useEffect, useState } from 'react';
import { Check, Cpu, Database, FileImage, Info, Palette, RefreshCw, Server, Trash2, Microscope } from '../components/icons';
import { Card, ConfirmDialog, ErrorPanel, PageHeader, Spinner } from '../components/ui';
import { THEMES, useTheme } from '../components/Theme';
import { useToast } from '../components/Toast';
import { api, errorMessage } from '../services/api';

function StatusRow({ label, ok, detail, loading }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-line/40 py-3 text-sm last:border-0">
      <span className="text-mute">{label}</span>
      <span className="flex items-center gap-2 font-medium text-ink">
        {loading ? <Spinner className="h-4 w-4 text-cyan-300" /> : <span className={`h-2.5 w-2.5 rounded-full ${ok ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]' : 'bg-rose-400'}`} />}
        {loading ? 'Checking…' : detail}
      </span>
    </div>
  );
}

export default function Settings() {
  const toast = useToast();
  const { theme, setTheme } = useTheme();
  const [info, setInfo] = useState(null);
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState(null);
  const [checking, setChecking] = useState(true);
  const [clearOpen, setClearOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const check = useCallback(() => {
    setChecking(true);
    setHealthError(null);
    Promise.all([api.health(), api.info()])
      .then(([h, i]) => {
        setHealth(h);
        setInfo(i);
      })
      .catch((e) => {
        setHealth(null);
        setHealthError(errorMessage(e));
      })
      .finally(() => setChecking(false));
  }, []);
  useEffect(check, [check]);

  const clear = async () => {
    setBusy(true);
    try {
      const r = await api.clearAll();
      toast.success(`Database cleared: ${r.deleted_count} investigation${r.deleted_count === 1 ? '' : 's'} removed.`);
      setClearOpen(false);
    } catch (e) {
      toast.error(errorMessage(e), 'Could not clear the database');
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader eyebrow="Configuration" title="Settings" subtitle="Application information, live backend status, algorithm descriptions and appearance." />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Backend and database status" icon={Server} action={<button className="btn-ghost btn-sm" onClick={check} disabled={checking}><RefreshCw className={`h-3.5 w-3.5 ${checking ? 'animate-spin' : ''}`} /> Refresh</button>}>
          {healthError && <ErrorPanel title="Backend unreachable" message={healthError} />}
          {!healthError && (
            <div>
              <StatusRow label="FastAPI backend" loading={checking && !health} ok={health?.status === 'ok'} detail={health ? (health.status === 'ok' ? `Online · v${health.version}` : 'Degraded') : '—'} />
              <StatusRow label="SQLite database" loading={checking && !health} ok={health?.database.status === 'ok'} detail={health ? (health.database.status === 'ok' ? 'Connected' : 'Error') : '—'} />
              <StatusRow label="Computer-vision engine" loading={checking && !health} ok={Boolean(health)} detail={health ? `OpenCV ${health.engine.opencv} · NumPy ${health.engine.numpy}` : '—'} />
              <StatusRow label="Residual backend" loading={checking && !health} ok={Boolean(health)} detail={health ? health.engine.residual_backend : '—'} />
              <StatusRow label="Storage folders" loading={checking && !health} ok={health && Object.values(health.storage).every(Boolean)} detail={health ? (Object.values(health.storage).every(Boolean) ? 'uploads · results · reports ready' : 'Missing folder') : '—'} />
            </div>
          )}
        </Card>

        <Card title="Application information" icon={Info}>
          <dl className="space-y-3 text-sm">
            {[
              ['Application', info?.app || 'IMAGEGUARD AI'],
              ['Description', info?.tagline || 'Intelligent Image Forgery Detection and Localization System'],
              ['Version', info?.version || '—'],
              ['Algorithm set', health?.engine.algorithm_version || '—'],
              ['Analysis resolution', info ? `longest side ${info.analysis_max_dimension}px` : '—'],
              ['Default heat-map threshold', info ? info.default_threshold.toFixed(2) : '—'],
            ].map(([k, v]) => (
              <div key={k} className="flex justify-between gap-6 border-b border-line/40 pb-2.5 last:border-0">
                <dt className="shrink-0 text-mute">{k}</dt>
                <dd className="text-right font-medium text-ink">{v}</dd>
              </div>
            ))}
          </dl>
        </Card>

        <Card title="Supported images" icon={FileImage}>
          <div className="mb-4 flex flex-wrap gap-2">
            {(info?.supported_formats || ['JPG', 'JPEG', 'PNG', 'WEBP']).map((f) => (
              <span key={f} className="chip border-cyan-300/30 bg-cyan-400/10 text-cyan-200">{f}</span>
            ))}
          </div>
          <ul className="space-y-2 text-sm text-mute">
            <li>Maximum file size: <strong className="text-ink">{info?.max_upload_mb ?? 15} MB</strong></li>
            <li>Minimum size: <strong className="text-ink">{info?.min_side_px ?? 64} px</strong> on each side</li>
            <li>The real file content is checked, not just the extension; corrupt or disguised files are rejected.</li>
            <li>Large images are downscaled for analysis. The uploaded original is never modified.</li>
          </ul>
        </Card>

        <Card title="Theme" icon={Palette}>
          <div className="grid gap-3">
            {THEMES.map((t) => (
              <button key={t.key} onClick={() => setTheme(t.key)} className={`flex items-center gap-4 rounded-xl border p-3.5 text-left transition ${theme === t.key ? 'border-cyan-300/60 bg-cyan-400/10' : 'border-line/60 bg-raised/30 hover:border-line'}`} aria-pressed={theme === t.key}>
                <span className="flex overflow-hidden rounded-lg ring-1 ring-line">
                  {t.swatch.map((c) => <span key={c} className="h-9 w-6" style={{ background: c }} />)}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold text-ink">{t.label}</span>
                  <span className="block text-xs text-mute">{t.description}</span>
                </span>
                {theme === t.key && <Check className="h-5 w-5 text-cyan-300" />}
              </button>
            ))}
          </div>
        </Card>
      </div>

      <Card title="Algorithm descriptions" icon={Microscope} className="mt-6">
        {!info ? (
          <p className="text-sm text-mute">{checking ? 'Loading…' : 'Algorithm descriptions are provided by the backend and appear once it is reachable.'}</p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {info.algorithms.map((a) => (
              <div key={a.key} className="glass-raised p-4">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-display text-sm font-semibold text-ink">{a.name}</h3>
                  <span className="chip border-line/60 text-[11px] text-mute">{a.category}</span>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-mute">{a.description}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Data management" icon={Database}>
          <p className="text-sm leading-relaxed text-mute">
            Investigations, uploaded images, visualisations and reports are stored on this computer inside the project’s backend folder. Clearing the
            database deletes all of them permanently.
          </p>
          <button className="btn-danger mt-4" onClick={() => setClearOpen(true)}>
            <Trash2 className="h-4 w-4" /> Clear database and history
          </button>
        </Card>
        <Card title="About this project" icon={Cpu}>
          <p className="text-sm leading-relaxed text-mute">
            IMAGEGUARD AI is a Computer Graphics &amp; Image Processing (CGIP) mini-project. It combines classical forensic techniques — ORB/RANSAC, ELA, noise,
            illumination, texture and residual analysis — into an explainable investigation workflow. Scores are heuristic estimates, never proof.
          </p>
        </Card>
      </div>

      <ConfirmDialog
        open={clearOpen}
        title="Clear the database?"
        message="Every investigation, uploaded image, visualisation and PDF report will be permanently deleted. This cannot be undone."
        confirmLabel="Clear database"
        busy={busy}
        onConfirm={clear}
        onCancel={() => setClearOpen(false)}
      />
    </>
  );
}
