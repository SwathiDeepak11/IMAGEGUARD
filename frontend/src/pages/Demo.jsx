import { useCallback, useEffect, useState } from 'react';
import { Copy, Eraser, FlaskConical, Layers, Play, RefreshCw, Scissors } from '../components/icons';
import { Card, EmptyState, ErrorPanel, PageHeader, Spinner } from '../components/ui';
import { useToast } from '../components/Toast';
import { api, assetUrl, errorMessage } from '../services/api';
import { navigate } from '../services/router';

const ICONS = { copy_move: Copy, splicing: Scissors, object_removal: Eraser };

function DemoCard({ demo, busyKey, onRun }) {
  const [showTruth, setShowTruth] = useState(false);
  const Icon = ICONS[demo.category] || Layers;
  const busy = (k) => busyKey === `${demo.id}:${k}`;
  return (
    <article className="glass overflow-hidden">
      <div className="border-b border-line/50 p-5">
        <div className="flex items-start gap-4">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-electric/30 to-violet-500/25 ring-1 ring-line">
            <Icon className="h-5 w-5 text-cyan-200" />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-lg font-semibold text-ink">{demo.title}</h2>
              <span className="chip border-violet-400/30 bg-violet-500/10 text-violet-200">Synthetic demonstration</span>
            </div>
            <p className="mt-1 text-sm text-ink/90">{demo.summary}</p>
            <p className="mt-1 text-xs leading-relaxed text-mute">{demo.how}</p>
          </div>
        </div>
      </div>

      <div className="grid gap-px bg-line/40 sm:grid-cols-2">
        {[
          ['Original (untouched)', demo.original_url],
          ['Manipulated', demo.manipulated_url],
        ].map(([label, url]) => (
          <figure key={label} className="relative bg-surface">
            <img src={assetUrl(url)} alt={label} loading="lazy" className="aspect-[3/2] w-full object-cover" />
            {showTruth && label === 'Manipulated' && (
              <img src={assetUrl(demo.truth_mask_url)} alt="Known manipulated area" className="absolute inset-0 aspect-[3/2] h-full w-full object-cover opacity-50 mix-blend-screen" />
            )}
            <figcaption className="absolute left-2 top-2 rounded-md bg-black/65 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-white backdrop-blur">{label}</figcaption>
          </figure>
        ))}
      </div>

      <div className="flex flex-col gap-3 p-5">
        <label className="flex items-center gap-2 text-xs text-mute">
          <input type="checkbox" className="h-4 w-4 accent-cyan-300" checked={showTruth} onChange={(e) => setShowTruth(e.target.checked)} />
          Reveal where the image was manipulated (known ground truth)
        </label>
        <div className="flex flex-wrap gap-2">
          <button className="btn-primary" disabled={Boolean(busyKey)} onClick={() => onRun(demo, { use: 'manipulated' }, 'manipulated')}>
            {busy('manipulated') ? <Spinner className="h-4 w-4" /> : <Play className="h-4 w-4" />} Run Detection
          </button>
          <button className="btn-ghost" disabled={Boolean(busyKey)} onClick={() => onRun(demo, { use: 'manipulated', analysis_type: 'full' }, 'full')}>
            {busy('full') ? <Spinner className="h-4 w-4" /> : <Layers className="h-4 w-4" />} Full analysis
          </button>
          <button className="btn-ghost" disabled={Boolean(busyKey)} onClick={() => onRun(demo, { use: 'original', analysis_type: 'full' }, 'original')}>
            {busy('original') ? <Spinner className="h-4 w-4" /> : <RefreshCw className="h-4 w-4" />} Analyze original (control)
          </button>
        </div>
        <p className="text-xs text-mute">
          Run Detection uses the <strong className="text-ink/90">{demo.recommended_analysis.replace('_', '-')}</strong> analysis. The control run shows what the same detectors report on the untouched image.
        </p>
      </div>
    </article>
  );
}

export default function Demo() {
  const toast = useToast();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [busyKey, setBusyKey] = useState(null);
  const [generating, setGenerating] = useState(false);

  const load = useCallback(() => {
    setError(null);
    api.demos().then(setData).catch((e) => setError(errorMessage(e)));
  }, []);
  useEffect(load, [load]);

  const generate = async (force) => {
    setGenerating(true);
    try {
      setData(await api.generateDemos(force));
      toast.success(force ? 'Demonstrations regenerated.' : 'Demonstrations generated.');
    } catch (e) {
      toast.error(errorMessage(e), 'Could not generate the demonstrations');
    } finally {
      setGenerating(false);
    }
  };

  const run = async (demo, body, key) => {
    setBusyKey(`${demo.id}:${key}`);
    try {
      const r = await api.analyzeDemo(demo.id, body);
      navigate(`/analyzing/${r.investigation_id}`);
    } catch (e) {
      toast.error(errorMessage(e), 'Could not start the analysis');
      setBusyKey(null);
    }
  };

  const ready = data && data.demos.length > 0 && data.demos.every((d) => d.generated);

  return (
    <>
      <PageHeader
        eyebrow="Reproducible examples"
        title="Demonstration gallery"
        subtitle="Artificially manipulated images created by IMAGEGUARD AI itself — no external dataset. Run the real forensic engine on them and compare with the known truth."
        actions={
          ready && (
            <button className="btn-ghost" onClick={() => generate(true)} disabled={generating}>
              {generating ? <Spinner className="h-4 w-4" /> : <RefreshCw className="h-4 w-4" />} Regenerate
            </button>
          )
        }
      />

      <div className="mb-6 flex items-start gap-3 rounded-xl border border-violet-400/30 bg-violet-500/10 p-4 text-sm text-violet-100/90">
        <FlaskConical className="mt-0.5 h-5 w-5 shrink-0 text-violet-300" />
        <p>
          {data?.notice || 'These are synthetic demonstrations for teaching purposes. They are not real forensic evidence.'} Each uses a sample photograph, simulated
          camera noise and JPEG compression, and a deterministic manipulation, so results are reproducible.
        </p>
      </div>

      {error && <ErrorPanel title="Demonstrations could not be loaded" message={error} onRetry={load} />}
      {!error && !data && <div className="grid gap-6 xl:grid-cols-2">{[0, 1, 2].map((i) => <div key={i} className="skeleton h-96" />)}</div>}

      {data && !ready && (
        <EmptyState
          icon={FlaskConical}
          title="The demonstration images are not generated yet"
          message="They are created locally by the manipulation-generation utility; this takes a few seconds."
          action={
            <button className="btn-primary" onClick={() => generate(false)} disabled={generating}>
              {generating ? <Spinner className="h-4 w-4" /> : <FlaskConical className="h-4 w-4" />} Generate demonstrations
            </button>
          }
        />
      )}

      {ready && (
        <div className="grid gap-6 xl:grid-cols-2">
          {data.demos.map((d) => (
            <DemoCard key={d.id} demo={d} busyKey={busyKey} onRun={run} />
          ))}
        </div>
      )}

      <Card title="Why these examples are honest" icon={FlaskConical} className="mt-8">
        <ul className="grid gap-3 text-sm leading-relaxed text-mute md:grid-cols-3">
          <li><strong className="text-ink">Known ground truth.</strong> Because the manipulation is generated here, the exact altered area is known, so results can be scored (precision / recall / IoU).</li>
          <li><strong className="text-ink">A control is included.</strong> The untouched original is analysed with the same settings, so you can see what a clean image looks like to each detector.</li>
          <li><strong className="text-ink">Constructed to be detectable.</strong> Real forgeries are usually harder. These examples show the principle behind each detector, not real-world accuracy.</li>
        </ul>
      </Card>
    </>
  );
}
