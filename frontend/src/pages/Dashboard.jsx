import { useCallback, useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Activity, AlertTriangle, ArrowRight, CheckCircle2, Clock, Image as ImageIcon, ScanSearch, ShieldCheck, Upload } from '../components/icons';
import { AssessmentBadge, Card, EmptyState, ErrorPanel, PageHeader, StatCard, StatusBadge } from '../components/ui';
import { api, assetUrl, errorMessage } from '../services/api';
import { CATEGORY_COLORS, formatDateTime, formatDuration, typeLabel } from '../services/format';
import { Link, navigate } from '../services/router';

const TOOLTIP_STYLE = {
  background: 'rgb(13 20 38 / 0.96)',
  border: '1px solid rgb(40 55 90)',
  borderRadius: 12,
  color: '#e2e8f5',
  fontSize: 12,
};

function monthLabel(key) {
  const [y, m] = key.split('-').map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString(undefined, { month: 'short' });
}

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(() => {
    setError(null);
    api
      .dashboard()
      .then(setStats)
      .catch((e) => setError(errorMessage(e)));
  }, []);
  useEffect(load, [load]);

  const loading = !stats && !error;
  const empty = stats && stats.total_analyzed === 0 && stats.recent.length === 0;
  const monthly = (stats?.monthly || []).map((m) => ({ ...m, label: monthLabel(m.month) }));
  const hasMonthly = monthly.some((m) => m.total > 0);

  return (
    <>
      <PageHeader
        eyebrow="Overview"
        title="Investigation dashboard"
        subtitle="Every figure on this page is calculated from the investigation history stored in the local database."
        actions={
          <button className="btn-primary" onClick={() => navigate('/analyze')}>
            <Upload className="h-4 w-4" /> Quick upload
          </button>
        }
      />
      {error && (
        <div className="mb-6">
          <ErrorPanel title="Dashboard data is unavailable" message={error} onRetry={load} />
        </div>
      )}

      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Images analysed" value={stats?.total_analyzed ?? 0} icon={ImageIcon} loading={loading} hint={stats?.failed ? `${stats.failed} failed run(s) not counted` : 'Completed analyses'} />
        <StatCard label="Authentic-looking" value={stats?.authentic_looking ?? 0} icon={ShieldCheck} accent="text-emerald-300" loading={loading} hint="No significant evidence detected" />
        <StatCard label="Potentially manipulated" value={stats?.potentially_manipulated ?? 0} icon={AlertTriangle} accent="text-rose-300" loading={loading} hint={stats ? `${stats.inconclusive} inconclusive` : ''} />
        <StatCard label="Average analysis time" value={stats?.average_duration_seconds != null ? formatDuration(stats.average_duration_seconds) : '—'} icon={Clock} accent="text-violet-300" loading={loading} hint="Including report generation" />
      </div>

      {empty ? (
        <EmptyState
          icon={ScanSearch}
          title="No investigations yet"
          message="Upload an image, or run one of the synthetic demonstrations, to start filling this dashboard with real results."
          action={
            <div className="flex flex-wrap justify-center gap-2">
              <Link to="/analyze" className="btn-primary"><Upload className="h-4 w-4" /> Upload an image</Link>
              <Link to="/demo" className="btn-ghost">Try a demonstration</Link>
            </div>
          }
        />
      ) : (
        <>
          <div className="mb-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)]">
            <Card title="Detection type distribution" icon={Activity}>
              {stats && stats.type_distribution.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={stats.type_distribution} dataKey="count" nameKey="label" innerRadius={58} outerRadius={88} paddingAngle={3} stroke="none">
                        {stats.type_distribution.map((d) => (
                          <Cell key={d.key} fill={CATEGORY_COLORS[d.key] || '#64748b'} />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Legend wrapperStyle={{ fontSize: 12, color: '#8897b7' }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="py-16 text-center text-sm text-mute">{loading ? 'Loading…' : 'No completed analyses yet.'}</p>
              )}
            </Card>
            <Card title="Analyses per month" icon={Activity}>
              {hasMonthly ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={monthly} margin={{ top: 4, right: 8, left: -18, bottom: 0 }}>
                      <CartesianGrid stroke="rgb(40 55 90 / 0.5)" vertical={false} />
                      <XAxis dataKey="label" tick={{ fill: '#8897b7', fontSize: 11 }} axisLine={false} tickLine={false} />
                      <YAxis allowDecimals={false} tick={{ fill: '#8897b7', fontSize: 11 }} axisLine={false} tickLine={false} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: 'rgb(255 255 255 / 0.04)' }} />
                      <Legend wrapperStyle={{ fontSize: 12, color: '#8897b7' }} />
                      <Bar dataKey="no_evidence" name="No evidence" stackId="a" fill="#34d399" />
                      <Bar dataKey="inconclusive" name="Inconclusive" stackId="a" fill="#fbbf24" />
                      <Bar dataKey="suspicious" name="Suspicious" stackId="a" fill="#fb7185" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="py-16 text-center text-sm text-mute">{loading ? 'Loading…' : 'No analyses in the last 12 months.'}</p>
              )}
            </Card>
          </div>

          <div className="mb-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
            <Card title="Recent investigations" icon={ImageIcon} action={<Link to="/history" className="text-xs font-semibold text-cyan-300 hover:underline">View all</Link>}>
              <ul className="space-y-3">
                {(stats?.recent || []).slice(0, 4).map((r) => (
                  <li key={r.id}>
                    <Link to={`/results/${r.id}`} className="glass-raised flex items-center gap-3 p-2.5 transition hover:border-cyan-300/40">
                      <div className="h-14 w-14 shrink-0 overflow-hidden rounded-lg bg-canvas/70">
                        {r.thumbnail_url ? <img src={assetUrl(r.thumbnail_url)} alt="" className="h-full w-full object-cover" /> : <ImageIcon className="m-4 h-6 w-6 text-mute" />}
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-ink">{r.filename}</p>
                        <p className="text-xs text-mute">{formatDateTime(r.created_at)}</p>
                      </div>
                      {r.status === 'completed' ? <AssessmentBadge assessment={r.assessment} /> : <StatusBadge status={r.status} />}
                    </Link>
                  </li>
                ))}
                {loading && [0, 1, 2].map((i) => <li key={i} className="skeleton h-[4.5rem]" />)}
              </ul>
            </Card>

            <Card title="Recent activity" icon={Activity}>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[34rem] text-sm">
                  <thead>
                    <tr className="border-b border-line/50 text-left text-xs uppercase tracking-wider text-mute">
                      <th className="py-2.5 pr-3 font-semibold">Image</th>
                      <th className="py-2.5 pr-3 font-semibold">Analysis</th>
                      <th className="py-2.5 pr-3 font-semibold">Result</th>
                      <th className="py-2.5 pr-3 text-right font-semibold">Score</th>
                      <th className="py-2.5 text-right font-semibold">When</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(stats?.recent || []).map((r) => (
                      <tr key={r.id} className="cursor-pointer border-b border-line/30 transition hover:bg-raised/40" onClick={() => navigate(`/results/${r.id}`)}>
                        <td className="max-w-[12rem] truncate py-3 pr-3 font-medium text-ink">{r.filename}</td>
                        <td className="py-3 pr-3 text-mute">{r.analysis_type ? typeLabel(r.analysis_type) : '—'}</td>
                        <td className="py-3 pr-3">{r.status === 'completed' ? <AssessmentBadge assessment={r.assessment} /> : <StatusBadge status={r.status} />}</td>
                        <td className="py-3 pr-3 text-right font-mono text-ink">{r.suspicion_score != null ? Math.round(r.suspicion_score) : '—'}</td>
                        <td className="py-3 text-right text-xs text-mute">{formatDateTime(r.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
        </>
      )}
    </>
  );
}
