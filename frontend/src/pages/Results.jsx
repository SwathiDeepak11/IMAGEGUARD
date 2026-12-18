import { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertTriangle, ArrowRight, Camera, ChevronRight, Clock, Download, FileText, FlaskConical, Gauge, Layers, RefreshCw, Trash2, X, Fingerprint, ZoomIn } from '../components/icons';
import ImageViewer from '../components/ImageViewer';
import { AssessmentBadge, Card, ConfirmDialog, Disclaimer, EmptyState, ErrorPanel, PageHeader, ScoreGauge, Spinner } from '../components/ui';
import { useToast } from '../components/Toast';
import { api, assetUrl, errorMessage } from '../services/api';
import { ANALYSIS_TYPES, ASSESSMENTS, REGION_COLORS, formatBytes, formatDateTime, formatDuration, orNA, typeLabel } from '../services/format';
import { Link, navigate } from '../services/router';

const GALLERY_INFO = {
  heatmap: ['Suspicion heat-map', 'Fused output of all methods that ran. Brighter = more clues agree.'],
  mask: ['Tampering mask', 'Binary mask of pixels at or above the default threshold (speckle removed).'],
  overlay: ['Overlay', 'Suspicious pixels shown over the original image.'],
  comparison: ['Side-by-side comparison', 'Original next to the analysed overlay.'],
  ela: ['Error Level Analysis image', 'JPEG re-compression residual, rescaled for display.'],
  copy_move_matches: ['Copy-move keypoint matches', 'Lines join ORB keypoints that were verified as duplicates by RANSAC.'],
};

function Lightbox({ item, onClose }) {
  useEffect(() => {
    if (!item) return undefined;
    const onKey = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [item, onClose]);
  if (!item) return null;
  return (
    <div className="fixed inset-0 z-[95] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={item.title}>
      <div className="absolute inset-0 bg-black/85 backdrop-blur-sm" onClick={onClose} />
      <div className="relative max-h-full max-w-5xl animate-fade-up">
        <button onClick={onClose} className="absolute -top-3 -right-3 z-10 rounded-full bg-raised p-2 text-ink ring-1 ring-line hover:bg-line" aria-label="Close">
          <X className="h-4 w-4" />
        </button>
        <img src={item.url} alt={item.title} className="max-h-[85vh] w-auto rounded-xl ring-1 ring-line" />
        <p className="mt-2 text-center text-sm text-mute">{item.title}</p>
      </div>
    </div>
  );
}

function ScoreBars({ breakdown }) {
  const labels = { copy_move: 'Copy-move', splicing: 'Splicing', object_removal: 'Object removal' };
  const entries = Object.entries(breakdown || {});
  if (!entries.length) return null;
  return (
    <div className="space-y-2.5">
      {entries.map(([k, v]) => (
        <div key={k}>
          <div className="mb-1 flex justify-between text-xs">
            <span className="text-mute">{labels[k] || k}</span>
            <span className="font-mono text-ink">{Math.round(v)}</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-line/60">
            <div className="h-full rounded-full bg-gradient-to-r from-cyan-300 to-violet-500" style={{ width: `${Math.max(2, v)}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

function Fact({ icon: Icon, label, value }) {
  return (
    <div className="flex items-center gap-3">
      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-raised/70 ring-1 ring-line">
        <Icon className="h-4 w-4 text-cyan-300" />
      </div>
      <div className="min-w-0">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-mute">{label}</p>
        <p className="truncate text-sm font-semibold text-ink">{value}</p>
      </div>
    </div>
  );
}

function MetadataTable({ meta }) {
  const yn = (v) => (v ? 'Yes' : 'No');
  const rows = [
    ['File name', meta.file_name],
    ['Image format', meta.format],
    ['Dimensions', meta.width ? `${meta.width} × ${meta.height} px (${meta.megapixels} MP)` : null],
    ['Colour mode', meta.color_mode],
    ['File size', meta.file_size_bytes != null ? formatBytes(meta.file_size_bytes) : null],
    ['EXIF available', yn(meta.exif_available)],
    ['Camera manufacturer', meta.camera_make],
    ['Camera model', meta.camera_model],
    ['Lens', meta.lens_model],
    ['Creation timestamp', meta.creation_timestamp],
    ['Software', meta.software],
    ['Exposure / aperture / ISO', [meta.exposure_time, meta.f_number && `f/${meta.f_number}`, meta.iso && `ISO ${meta.iso}`].filter(Boolean).join(' · ') || null],
    ['Estimated JPEG quality', meta.estimated_jpeg_quality],
    ['GPS data present', yn(meta.gps_data_present)],
  ];
  return (
    <div>
      <dl className="grid gap-x-8 gap-y-0 sm:grid-cols-2">
        {rows.map(([k, v]) => (
          <div key={k} className="flex items-baseline justify-between gap-4 border-b border-line/40 py-2.5 text-sm">
            <dt className="shrink-0 text-mute">{k}</dt>
            <dd className={`break-all text-right font-medium ${v == null || v === '' ? 'text-mute/70' : 'text-ink'}`}>{orNA(v)}</dd>
          </div>
        ))}
      </dl>
      {meta.notes?.map((n) => (
        <p key={n} className="mt-3 rounded-lg bg-raised/50 p-3 text-xs leading-relaxed text-mute">
          {n}
        </p>
      ))}
    </div>
  );
}

export default function Results({ id }) {
  const toast = useToast();
  const [inv, setInv] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [highlight, setHighlight] = useState(null);
  const [lightbox, setLightbox] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [busy, setBusy] = useState(false);
  const [rerunType, setRerunType] = useState('full');

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    api
      .investigation(id)
      .then((d) => {
        if (d.status === 'processing') {
          navigate(`/analyzing/${id}`);
          return;
        }
        setInv(d);
        setRerunType(d.analysis_type || 'full');
      })
      .catch((e) => setError(errorMessage(e)))
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(load, [load]);

  const gallery = useMemo(() => {
    if (!inv?.visualizations) return [];
    const methodNames = Object.fromEntries((inv.findings?.methods || []).map((m) => [`map_${m.key}`, m.name]));
    return Object.entries(inv.visualizations)
      .filter(([k]) => GALLERY_INFO[k] || k.startsWith('map_'))
      .map(([k, url]) => ({
        key: k,
        title: GALLERY_INFO[k]?.[0] || `${methodNames[k] || k} map`,
        text: GALLERY_INFO[k]?.[1] || 'Suspicion produced by this single method (0 = normal, 1 = strongly inconsistent).',
        url: assetUrl(url),
      }));
  }, [inv]);

  const rerun = async () => {
    setBusy(true);
    try {
      await api.analyze(id, rerunType);
      navigate(`/analyzing/${id}`);
    } catch (e) {
      toast.error(errorMessage(e), 'Could not re-run the analysis');
      setBusy(false);
    }
  };

  const doDelete = async () => {
    setBusy(true);
    try {
      await api.remove(id);
      toast.success('Investigation deleted.');
      navigate('/history');
    } catch (e) {
      toast.error(errorMessage(e));
      setBusy(false);
      setConfirmDelete(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="skeleton h-12 w-2/3" />
        <div className="skeleton h-52 w-full" />
        <div className="skeleton h-96 w-full" />
      </div>
    );
  }
  if (error) {
    return (
      <>
        <Link to="/history" className="btn-ghost btn-sm mb-5">← Investigations</Link>
        <ErrorPanel title="Investigation not available" message={error} onRetry={load} />
      </>
    );
  }
  if (!inv) return null;

  if (inv.status === 'failed') {
    return (
      <>
        <PageHeader eyebrow={`Investigation ${inv.id}`} title={inv.filename} />
        <ErrorPanel title="The analysis failed" message={inv.error || 'The analysis could not be completed.'} onRetry={rerun} />
      </>
    );
  }
  if (inv.status !== 'completed' || !inv.findings) {
    return (
      <EmptyState
        icon={Gauge}
        title="This image has not been analysed yet"
        message="Run an analysis to see the forensic results."
        action={<button className="btn-primary" onClick={rerun} disabled={busy}>Run full analysis</button>}
      />
    );
  }

  const f = inv.findings;
  const meta = ASSESSMENTS[inv.assessment] || ASSESSMENTS.inconclusive;
  const v = inv.visualizations;
  const cm = f.copy_move;

  return (
    <>
      <nav className="mb-5 flex items-center gap-1.5 text-sm text-mute">
        <Link to="/history" className="hover:text-ink">Investigations</Link>
        <ChevronRight className="h-3.5 w-3.5" />
        <span className="font-mono text-ink">{inv.id}</span>
      </nav>

      <PageHeader
        eyebrow="Forensic results"
        title={inv.filename}
        subtitle={`${typeLabel(inv.analysis_type)} · ${formatDateTime(inv.created_at)}`}
        actions={
          <>
            {inv.report_url && (
              <a className="btn-primary" href={assetUrl(inv.report_url)} download>
                <FileText className="h-4 w-4" /> Download PDF report
              </a>
            )}
            {v.overlay && (
              <a className="btn-ghost" href={`${assetUrl(v.overlay)}?download=true`}>
                <Download className="h-4 w-4" /> Overlay
              </a>
            )}
            <button className="btn-danger" onClick={() => setConfirmDelete(true)}>
              <Trash2 className="h-4 w-4" /> Delete
            </button>
          </>
        }
      />

      {inv.is_demo && (
        <div className="mb-5 flex items-start gap-3 rounded-xl border border-violet-400/30 bg-violet-500/10 p-4 text-sm text-violet-100/90">
          <FlaskConical className="mt-0.5 h-5 w-5 shrink-0 text-violet-300" />
          <p>
            <strong className="text-violet-200">Synthetic demonstration.</strong> This image was generated by IMAGEGUARD AI for teaching purposes
            ({inv.demo_kind === 'original' ? 'the untouched control image' : 'the manipulated image'}). It is not real forensic evidence.
          </p>
        </div>
      )}

      {/* assessment */}
      <section className={`glass mb-6 grid gap-6 border p-6 md:grid-cols-[auto_1fr] lg:grid-cols-[auto_1.2fr_1fr] ${meta.panel}`}>
        <div className="flex items-center justify-center md:justify-start">
          <ScoreGauge score={inv.suspicion_score} assessment={inv.assessment} />
        </div>
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-mute">Overall assessment</p>
          <h2 className={`mt-1 font-display text-2xl font-semibold sm:text-3xl ${meta.text}`}>{meta.label}</h2>
          <p className="mt-2 text-sm text-mute">
            Estimated suspicion score <strong className="text-ink">{Math.round(inv.suspicion_score)} / 100</strong> — an algorithmic estimate, not a probability.
          </p>
          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            <Fact icon={Fingerprint} label="Detection category" value={inv.category || 'None detected'} />
            <Fact icon={Layers} label="Suspicious regions" value={f.region_count} />
            <Fact icon={Clock} label="Analysis duration" value={formatDuration(f.duration_seconds)} />
            <Fact icon={Camera} label="Analysed at" value={`${f.image.analysis_width} × ${f.image.analysis_height} px`} />
          </div>
        </div>
        <div className="md:col-span-2 lg:col-span-1">
          <p className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-mute">Score by detector family</p>
          <ScoreBars breakdown={f.score_breakdown} />
          <p className="mt-4 text-xs leading-relaxed text-mute">
            ≥ 55 suspicious · 30–54 inconclusive · &lt; 30 no significant evidence. Thresholds are heuristic.
          </p>
        </div>
      </section>
      <Disclaimer className="mb-8" />

      {/* viewer + regions */}
      <div className="mb-8 grid gap-6 xl:grid-cols-[minmax(0,1fr)_21rem]">
        <ImageViewer originalUrl={v.original} heatUrl={v.heat} heatmapUrl={v.heatmap} regions={f.regions} defaultThreshold={f.heat_threshold} highlightId={highlight} />
        <Card title={`Suspicious regions (${f.region_count})`} icon={Layers} className="h-fit">
          {f.regions.length === 0 ? (
            <p className="text-sm leading-relaxed text-mute">
              No region reached the heat-map threshold ({f.heat_threshold.toFixed(2)}). Lower the threshold in the viewer to inspect weaker clues.
            </p>
          ) : (
            <ul className="space-y-2.5">
              {f.regions.map((r, i) => (
                <li key={r.id}>
                  <button
                    onClick={() => setHighlight(highlight === r.id ? null : r.id)}
                    className={`w-full rounded-xl border p-3 text-left transition ${highlight === r.id ? 'border-cyan-300/60 bg-cyan-400/10' : 'border-line/60 bg-raised/30 hover:border-line'}`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-2 text-sm font-semibold text-ink">
                        <span className="h-3 w-3 rounded-sm" style={{ background: REGION_COLORS[i % REGION_COLORS.length] }} />
                        Region {r.id}
                      </span>
                      <span className="font-mono text-xs text-mute">{r.area_percent.toFixed(2)}% · heat {r.mean_heat.toFixed(2)}</span>
                    </div>
                    <p className="mt-1 text-xs text-mute">
                      {r.category_label} · x {r.bbox.x}, y {r.bbox.y}, {r.bbox.width}×{r.bbox.height}px
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {r.contributors.length === 0 && <span className="text-xs text-mute">No single method above 0.30</span>}
                      {r.contributors.map((c) => (
                        <span key={c.method} className="chip border-line/60 bg-canvas/50 text-[11px] text-ink/90" title={`mean suspicion ${c.mean_suspicion}`}>
                          {c.name}
                          <span className="font-mono text-cyan-300">{c.mean_suspicion.toFixed(2)}</span>
                        </span>
                      ))}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {/* methods */}
      <Card title="Methods and their contribution" icon={Gauge} className="mb-8">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[40rem] text-sm">
            <thead>
              <tr className="border-b border-line/50 text-left text-xs uppercase tracking-wider text-mute">
                <th className="py-2.5 pr-4 font-semibold">Method</th>
                <th className="py-2.5 pr-4 font-semibold">Family</th>
                <th className="py-2.5 pr-4 font-semibold">Status</th>
                <th className="w-44 py-2.5 pr-4 font-semibold">Peak suspicion</th>
                <th className="py-2.5 text-right font-semibold">Area &gt; 0.5</th>
              </tr>
            </thead>
            <tbody>
              {f.methods.map((m) => (
                <tr key={`${m.category}-${m.key}`} className="border-b border-line/30 align-top">
                  <td className="py-3 pr-4">
                    <p className="font-medium text-ink">{m.name}</p>
                    <p className="mt-0.5 max-w-md text-xs leading-relaxed text-mute">{m.status === 'ok' ? m.description : m.error}</p>
                  </td>
                  <td className="py-3 pr-4 capitalize text-mute">{m.category.replace('_', ' ')}</td>
                  <td className="py-3 pr-4">
                    <span className={`chip ${m.status === 'ok' ? 'border-emerald-300/30 bg-emerald-400/10 text-emerald-300' : m.status === 'skipped' ? 'border-amber-300/30 bg-amber-400/10 text-amber-300' : 'border-rose-400/30 bg-rose-500/10 text-rose-300'}`}>
                      {m.status}
                    </span>
                  </td>
                  <td className="py-3 pr-4">
                    {m.status === 'ok' ? (
                      <div className="flex items-center gap-2.5">
                        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-line/60">
                          <div className="h-full rounded-full bg-gradient-to-r from-cyan-300 to-violet-500" style={{ width: `${Math.round(m.peak * 100)}%` }} />
                        </div>
                        <span className="w-9 text-right font-mono text-xs text-ink">{m.peak.toFixed(2)}</span>
                      </div>
                    ) : (
                      <span className="text-mute">—</span>
                    )}
                  </td>
                  <td className="py-3 text-right font-mono text-xs text-ink">{m.status === 'ok' ? `${m.area_percent.toFixed(1)}%` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* copy-move details */}
      {cm && (
        <Card title="Copy-move analysis details" icon={Layers} className="mb-8">
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
            <div>
              <div className="grid grid-cols-2 gap-3">
                {[
                  ['ORB keypoints', cm.keypoints],
                  ['Pairs after Lowe ratio', cm.pairs_after_ratio],
                  ['Pairs after spatial filter', cm.pairs_after_spatial],
                  ['RANSAC inliers', cm.inliers],
                ].map(([k, val]) => (
                  <div key={k} className="glass-raised p-3.5">
                    <p className="font-display text-2xl font-semibold text-ink">{val}</p>
                    <p className="mt-0.5 text-xs text-mute">{k}</p>
                  </div>
                ))}
              </div>
              {cm.transforms.length > 0 ? (
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="text-left uppercase tracking-wider text-mute">
                        <th className="py-2 pr-3">#</th><th className="pr-3">Inliers</th><th className="pr-3">Shift (px)</th><th className="pr-3">Rotation</th><th className="pr-3">Scale</th><th>Area</th>
                      </tr>
                    </thead>
                    <tbody className="font-mono text-ink">
                      {cm.transforms.map((t) => (
                        <tr key={t.index} className="border-t border-line/40">
                          <td className="py-2 pr-3">{t.index}</td><td className="pr-3">{t.inliers}</td>
                          <td className="pr-3">{t.dx.toFixed(0)}, {t.dy.toFixed(0)}</td><td className="pr-3">{t.rotation_deg.toFixed(1)}°</td>
                          <td className="pr-3">{t.scale.toFixed(2)}</td><td>{(t.area_fraction * 100).toFixed(1)}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="mt-4 text-sm leading-relaxed text-mute">{cm.notes?.[0] || 'No duplicated region was verified.'}</p>
              )}
            </div>
            {v.copy_move_matches && (
              <button className="group relative overflow-hidden rounded-xl ring-1 ring-line" onClick={() => setLightbox({ title: 'Copy-move keypoint matches', url: assetUrl(v.copy_move_matches) })}>
                <img src={assetUrl(v.copy_move_matches)} alt="Copy-move keypoint matches" className="w-full" />
                <span className="absolute bottom-2 right-2 flex items-center gap-1 rounded-md bg-black/70 px-2 py-1 text-[11px] text-white opacity-0 transition group-hover:opacity-100">
                  <ZoomIn className="h-3 w-3" /> Enlarge
                </span>
              </button>
            )}
          </div>
        </Card>
      )}

      {/* explanations & limitations */}
      <div className="mb-8 grid gap-6 lg:grid-cols-2">
        <Card title="Technical findings" icon={Fingerprint}>
          <ul className="space-y-3 text-sm leading-relaxed text-ink/90">
            {f.explanations.map((e, i) => (
              <li key={i} className="flex gap-2.5">
                <ArrowRight className="mt-1 h-3.5 w-3.5 shrink-0 text-cyan-300" /> {e}
              </li>
            ))}
            {f.warnings.map((w) => (
              <li key={w} className="flex gap-2.5 text-amber-200">
                <AlertTriangle className="mt-1 h-3.5 w-3.5 shrink-0" /> {w}
              </li>
            ))}
          </ul>
          {f.ground_truth_evaluation && (
            <div className="mt-5 rounded-xl border border-violet-400/30 bg-violet-500/10 p-4 text-sm">
              <p className="font-semibold text-violet-200">Ground-truth comparison (synthetic demonstration)</p>
              <p className="mt-1 text-xs text-mute">{f.ground_truth_evaluation.note}</p>
              <div className="mt-3 grid grid-cols-3 gap-3 text-center">
                {[['Precision', f.ground_truth_evaluation.precision], ['Recall', f.ground_truth_evaluation.recall], ['IoU', f.ground_truth_evaluation.iou]].map(([k, val]) => (
                  <div key={k} className="glass-raised p-2.5">
                    <p className="font-display text-xl font-semibold text-ink">{val.toFixed(2)}</p>
                    <p className="text-[11px] uppercase tracking-wider text-mute">{k}</p>
                  </div>
                ))}
              </div>
              {f.copy_move && <p className="mt-3 text-xs text-mute">For copy-move, both the source and the copy are highlighted, so precision against the pasted area alone is naturally about 0.5.</p>}
            </div>
          )}
        </Card>
        <Card title="Limitations of this analysis" icon={AlertTriangle}>
          <ul className="space-y-3 text-sm leading-relaxed text-mute">
            {f.limitations.map((l, i) => (
              <li key={i} className="flex gap-2.5">
                <span className="mt-2 h-1 w-3 shrink-0 rounded-full bg-amber-300/80" /> {l}
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {/* metadata */}
      <Card title="Image metadata" icon={Camera} className="mb-8">
        {inv.metadata ? <MetadataTable meta={inv.metadata} /> : <p className="text-sm text-mute">Not available</p>}
      </Card>

      {/* gallery */}
      <Card title="Evidence files" icon={Layers} className="mb-8">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {gallery.map((g) => (
            <figure key={g.key} className="glass-raised overflow-hidden">
              <button className="group relative block w-full" onClick={() => setLightbox(g)}>
                <img src={g.url} alt={g.title} loading="lazy" className="h-44 w-full object-cover" />
                <span className="absolute inset-0 flex items-center justify-center bg-black/0 opacity-0 transition group-hover:bg-black/40 group-hover:opacity-100">
                  <ZoomIn className="h-6 w-6 text-white" />
                </span>
              </button>
              <figcaption className="p-3.5">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-semibold text-ink">{g.title}</p>
                  <a href={`${g.url}?download=true`} className="text-mute hover:text-cyan-300" aria-label={`Download ${g.title}`}>
                    <Download className="h-4 w-4" />
                  </a>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-mute">{g.text}</p>
              </figcaption>
            </figure>
          ))}
        </div>
      </Card>

      {/* actions */}
      <Card title="Run another analysis on this image" icon={RefreshCw}>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <select className="input sm:max-w-xs" value={rerunType} onChange={(e) => setRerunType(e.target.value)} aria-label="Analysis type">
            {ANALYSIS_TYPES.map((t) => (
              <option key={t.key} value={t.key}>{t.label}</option>
            ))}
          </select>
          <button className="btn-cyan" onClick={rerun} disabled={busy}>
            {busy ? <Spinner className="h-4 w-4" /> : <RefreshCw className="h-4 w-4" />} Re-run analysis
          </button>
          <p className="text-xs text-mute">Replaces the stored result for this investigation.</p>
        </div>
      </Card>

      <Lightbox item={lightbox} onClose={() => setLightbox(null)} />
      <ConfirmDialog
        open={confirmDelete}
        title="Delete this investigation?"
        message="The uploaded image, all generated visualisations and the PDF report will be permanently removed."
        confirmLabel="Delete investigation"
        busy={busy}
        onConfirm={doDelete}
        onCancel={() => setConfirmDelete(false)}
      />
    </>
  );
}
