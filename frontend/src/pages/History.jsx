import { useCallback, useEffect, useState } from 'react';
import { ArrowUpDown, ChevronLeft, ChevronRight, Download, Eye, History as HistoryIcon, Image as ImageIcon, Search, Trash2, Upload } from '../components/icons';
import { AssessmentBadge, ConfirmDialog, EmptyState, ErrorPanel, PageHeader, StatusBadge } from '../components/ui';
import { useToast } from '../components/Toast';
import { api, assetUrl, errorMessage } from '../services/api';
import { ANALYSIS_TYPES, formatDateTime, formatDuration, typeLabel } from '../services/format';
import { Link, navigate } from '../services/router';

const PAGE_SIZE = 12;

export default function History() {
  const toast = useToast();
  const [search, setSearch] = useState('');
  const [debounced, setDebounced] = useState('');
  const [analysisType, setAnalysisType] = useState('');
  const [assessment, setAssessment] = useState('');
  const [sort, setSort] = useState('newest');
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [toDelete, setToDelete] = useState(null);
  const [clearOpen, setClearOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(search.trim()), 300);
    return () => clearTimeout(t);
  }, [search]);
  useEffect(() => setPage(1), [debounced, analysisType, assessment, sort]);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    api
      .history({ search: debounced || undefined, analysis_type: analysisType || undefined, assessment: assessment || undefined, sort, page, page_size: PAGE_SIZE })
      .then(setData)
      .catch((e) => setError(errorMessage(e)))
      .finally(() => setLoading(false));
  }, [debounced, analysisType, assessment, sort, page]);
  useEffect(load, [load]);

  const filtered = Boolean(debounced || analysisType || assessment);
  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  const confirmDelete = async () => {
    setBusy(true);
    try {
      await api.remove(toDelete.id);
      toast.success(`Deleted ${toDelete.filename}.`);
      setToDelete(null);
      if (data.items.length === 1 && page > 1) setPage(page - 1);
      else load();
    } catch (e) {
      toast.error(errorMessage(e), 'Could not delete');
    } finally {
      setBusy(false);
    }
  };

  const clearAll = async () => {
    setBusy(true);
    try {
      const r = await api.clearAll();
      toast.success(`History cleared (${r.deleted_count} investigation${r.deleted_count === 1 ? '' : 's'} removed).`);
      setClearOpen(false);
      setPage(1);
      load();
    } catch (e) {
      toast.error(errorMessage(e), 'Could not clear history');
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        eyebrow="Database"
        title="Investigation history"
        subtitle="Every analysis is stored in the local SQLite database and is still here after you restart the application."
        actions={
          <>
            <Link to="/analyze" className="btn-primary"><Upload className="h-4 w-4" /> New analysis</Link>
            <button className="btn-danger" onClick={() => setClearOpen(true)} disabled={!data || (data.total === 0 && !filtered)}>
              <Trash2 className="h-4 w-4" /> Clear history
            </button>
          </>
        }
      />

      <div className="glass mb-6 grid gap-3 p-4 md:grid-cols-2 xl:grid-cols-[1.6fr_1fr_1fr_1fr]">
        <label className="relative block">
          <span className="sr-only">Search by filename</span>
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-mute" />
          <input className="input pl-10" placeholder="Search by filename…" value={search} onChange={(e) => setSearch(e.target.value)} />
        </label>
        <select className="input" value={analysisType} onChange={(e) => setAnalysisType(e.target.value)} aria-label="Filter by analysis type">
          <option value="">All analysis types</option>
          {ANALYSIS_TYPES.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
        </select>
        <select className="input" value={assessment} onChange={(e) => setAssessment(e.target.value)} aria-label="Filter by result">
          <option value="">All results</option>
          <option value="suspicious">Suspicious indicators</option>
          <option value="inconclusive">Inconclusive</option>
          <option value="no_evidence">No significant evidence</option>
        </select>
        <div className="relative">
          <ArrowUpDown className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-mute" />
          <select className="input pl-10" value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort order">
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
          </select>
        </div>
      </div>

      {error && <ErrorPanel title="History could not be loaded" message={error} onRetry={load} />}

      {!error && loading && !data && (
        <div className="space-y-3">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton h-24" />)}</div>
      )}

      {!error && data && data.items.length === 0 && (
        <EmptyState
          icon={HistoryIcon}
          title={filtered ? 'No investigations match these filters' : 'No investigations yet'}
          message={filtered ? 'Try a different search term or clear the filters.' : 'Analysed images will be listed here with their results and reports.'}
          action={
            filtered ? (
              <button className="btn-ghost" onClick={() => { setSearch(''); setAnalysisType(''); setAssessment(''); }}>Clear filters</button>
            ) : (
              <Link to="/analyze" className="btn-primary"><Upload className="h-4 w-4" /> Analyze an image</Link>
            )
          }
        />
      )}

      {data && data.items.length > 0 && (
        <>
          <ul className="space-y-3">
            {data.items.map((r) => (
              <li key={r.id} className="glass flex flex-col gap-4 p-3.5 transition hover:border-cyan-300/30 sm:flex-row sm:items-center">
                <button onClick={() => navigate(`/results/${r.id}`)} className="h-24 w-full shrink-0 overflow-hidden rounded-xl bg-canvas/70 sm:h-20 sm:w-28" aria-label={`Open ${r.filename}`}>
                  {r.thumbnail_url ? <img src={assetUrl(r.thumbnail_url)} alt="" className="h-full w-full object-cover" loading="lazy" /> : <ImageIcon className="mx-auto h-8 w-8 text-mute" />}
                </button>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="truncate font-display text-base font-semibold text-ink">{r.filename}</p>
                    {r.is_demo && <span className="chip border-violet-400/30 bg-violet-500/10 text-violet-200">Demo</span>}
                  </div>
                  <p className="mt-1 text-xs text-mute">
                    {formatDateTime(r.created_at)} · {r.analysis_type ? typeLabel(r.analysis_type) : 'Not analysed'} · {r.width}×{r.height}px
                    {r.duration_seconds != null && ` · ${formatDuration(r.duration_seconds)}`}
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    {r.status === 'completed' ? <AssessmentBadge assessment={r.assessment} /> : <StatusBadge status={r.status} />}
                    {r.status === 'completed' && (
                      <>
                        <span className="chip border-line/60 text-ink">Score <span className="font-mono text-cyan-300">{Math.round(r.suspicion_score)}</span></span>
                        <span className="chip border-line/60 text-mute">{r.category}</span>
                      </>
                    )}
                  </div>
                </div>
                <div className="flex shrink-0 gap-2">
                  <Link to={`/results/${r.id}`} className="btn-ghost btn-sm"><Eye className="h-3.5 w-3.5" /> View report</Link>
                  {r.status === 'completed' && (
                    <a className="btn-ghost btn-sm" href={assetUrl(`/api/investigations/${r.id}/report`)} download aria-label="Download PDF report">
                      <Download className="h-3.5 w-3.5" /> PDF
                    </a>
                  )}
                  <button className="btn-danger btn-sm" onClick={() => setToDelete(r)} aria-label={`Delete ${r.filename}`}>
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
          <div className="mt-6 flex items-center justify-between text-sm text-mute">
            <span>{data.total} investigation{data.total === 1 ? '' : 's'}</span>
            <div className="flex items-center gap-2">
              <button className="btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft className="h-4 w-4" /> Prev</button>
              <span className="font-mono text-xs">Page {page} / {totalPages}</span>
              <button className="btn-ghost btn-sm" disabled={page >= totalPages} onClick={() => setPage(page + 1)}>Next <ChevronRight className="h-4 w-4" /></button>
            </div>
          </div>
        </>
      )}

      <ConfirmDialog
        open={Boolean(toDelete)}
        title="Delete this investigation?"
        message={toDelete ? `“${toDelete.filename}”, its visualisations and its PDF report will be permanently removed.` : ''}
        confirmLabel="Delete"
        busy={busy}
        onConfirm={confirmDelete}
        onCancel={() => setToDelete(null)}
      />
      <ConfirmDialog
        open={clearOpen}
        title="Clear the entire history?"
        message="All investigations, uploaded images, generated visualisations and PDF reports will be permanently deleted. This cannot be undone."
        confirmLabel="Clear everything"
        busy={busy}
        onConfirm={clearAll}
        onCancel={() => setClearOpen(false)}
      />
    </>
  );
}
