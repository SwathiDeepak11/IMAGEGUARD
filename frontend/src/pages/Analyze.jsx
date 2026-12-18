import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, ArrowRight, Copy, Eraser, FileImage, Layers, RefreshCw, Scissors, Trash2, UploadCloud } from '../components/icons';
import { AnalysisRun } from '../components/AnalysisRun';
import { ScanSequence, uploadStages } from '../components/ScanSequence';
import { Card, ErrorPanel, PageHeader } from '../components/ui';
import { useToast } from '../components/Toast';
import { api, errorMessage } from '../services/api';
import { ANALYSIS_TYPES, formatBytes } from '../services/format';

const MAX_BYTES = 15 * 1024 * 1024;
const EXTENSIONS = ['.jpg', '.jpeg', '.png', '.webp'];
const TYPE_ICONS = { layers: Layers, copy: Copy, scissors: Scissors, eraser: Eraser };

function validateFile(file) {
  const name = file.name.toLowerCase();
  if (!EXTENSIONS.some((e) => name.endsWith(e))) return 'Unsupported file type. Please choose a JPG, JPEG, PNG or WEBP image.';
  if (file.size === 0) return 'This file is empty.';
  if (file.size > MAX_BYTES) return `This file is ${formatBytes(file.size)}. The maximum allowed size is 15 MB.`;
  return null;
}

export default function Analyze() {
  const toast = useToast();
  const inputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [dims, setDims] = useState(null);
  const [problem, setProblem] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [analysisType, setAnalysisType] = useState('full');
  const [phase, setPhase] = useState('idle'); // idle | uploading | running | error
  const [uploadPct, setUploadPct] = useState(0);
  const [investigationId, setInvestigationId] = useState(null);
  const [runError, setRunError] = useState(null);

  useEffect(() => () => previewUrl && URL.revokeObjectURL(previewUrl), [previewUrl]);

  const choose = useCallback((f) => {
    if (!f) return;
    const err = validateFile(f);
    if (err) {
      setProblem(err);
      setFile(null);
      setPreviewUrl(null);
      setDims(null);
      return;
    }
    setProblem(null);
    setFile(f);
    const url = URL.createObjectURL(f);
    setPreviewUrl(url);
    setDims(null);
    const img = new Image();
    img.onload = () => setDims({ w: img.naturalWidth, h: img.naturalHeight });
    img.onerror = () => setProblem('This file could not be read as an image. It may be corrupt.');
    img.src = url;
  }, []);

  const clear = () => {
    setFile(null);
    setPreviewUrl(null);
    setDims(null);
    setProblem(null);
    if (inputRef.current) inputRef.current.value = '';
  };

  const onDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    choose(e.dataTransfer.files?.[0]);
  };

  const start = async () => {
    if (!file) return;
    setPhase('uploading');
    setUploadPct(0);
    setRunError(null);
    try {
      const up = await api.upload(file, setUploadPct);
      await api.analyze(up.investigation_id, analysisType);
      setInvestigationId(up.investigation_id);
      setPhase('running');
    } catch (err) {
      const msg = errorMessage(err);
      setRunError(msg);
      setPhase('error');
      toast.error(msg, 'Could not start the analysis');
    }
  };

  const format = useMemo(() => {
    if (!file) return '';
    const ext = file.name.split('.').pop().toUpperCase();
    return ext === 'JPG' ? 'JPEG' : ext;
  }, [file]);

  // ------------------------------------------------------------------ running views
  if (phase === 'uploading') {
    return (
      <>
        <PageHeader eyebrow="Analysis in progress" title="Scanning your image" subtitle="The file is being transferred to the local analysis server." />
        <ScanSequence stages={uploadStages('active')} previewUrl={previewUrl} uploadPercent={uploadPct} />
      </>
    );
  }
  if (phase === 'running') {
    return (
      <>
        <PageHeader eyebrow="Analysis in progress" title="Scanning your image" subtitle="Each step below is reported by the backend as it executes." />
        <AnalysisRun investigationId={investigationId} previewUrl={previewUrl} />
      </>
    );
  }

  // ------------------------------------------------------------------ select / configure view
  return (
    <>
      <PageHeader
        eyebrow="New investigation"
        title="Analyze an image"
        subtitle="Upload a photograph, choose which forensic analysis to run, and the backend will localise suspicious regions."
      />
      {phase === 'error' && (
        <div className="mb-6">
          <ErrorPanel title="The analysis could not be started" message={runError} onRetry={() => setPhase('idle')} />
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <div className="space-y-6">
          {!file ? (
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
              onClick={() => inputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && inputRef.current?.click()}
              className={`glass group flex min-h-[22rem] cursor-pointer flex-col items-center justify-center border-2 border-dashed px-6 text-center transition ${
                dragging ? 'border-cyan-300 bg-cyan-400/10 shadow-glow-cyan' : 'border-line/70 hover:border-cyan-300/50'
              }`}
            >
              <div className="relative mb-5">
                <span className="absolute inset-0 animate-pulse-ring rounded-full bg-cyan-300/30" />
                <div className="relative flex h-20 w-20 items-center justify-center rounded-full bg-gradient-to-br from-electric/30 to-violet-500/30 ring-1 ring-line">
                  <UploadCloud className="h-9 w-9 text-cyan-200" />
                </div>
              </div>
              <h2 className="font-display text-xl font-semibold text-ink">Drag &amp; drop an image here</h2>
              <p className="mt-1.5 text-sm text-mute">or browse your files</p>
              <button type="button" className="btn-primary mt-6" onClick={(e) => { e.stopPropagation(); inputRef.current?.click(); }}>
                <FileImage className="h-4 w-4" /> Browse files
              </button>
              <p className="mt-5 text-xs text-mute">JPG, JPEG, PNG or WEBP · up to 15 MB</p>
            </div>
          ) : (
            <Card pad="p-3">
              <div className="relative overflow-hidden rounded-xl bg-canvas/70 grid-bg">
                <img src={previewUrl} alt="Selected upload preview" className="mx-auto max-h-[28rem] w-auto max-w-full object-contain" />
              </div>
              <div className="mt-3 flex flex-wrap justify-end gap-2 px-1 pb-1">
                <button className="btn-ghost btn-sm" onClick={() => inputRef.current?.click()}>
                  <RefreshCw className="h-3.5 w-3.5" /> Replace
                </button>
                <button className="btn-danger btn-sm" onClick={clear}>
                  <Trash2 className="h-3.5 w-3.5" /> Remove
                </button>
              </div>
            </Card>
          )}
          <input
            ref={inputRef}
            type="file"
            accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={(e) => {
              choose(e.target.files?.[0]);
              e.target.value = '';
            }}
          />
          {problem && (
            <div role="alert" className="flex items-start gap-3 rounded-xl border border-rose-400/30 bg-rose-500/10 p-4 text-sm text-rose-200">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-300" />
              {problem}
            </div>
          )}
        </div>

        <div className="space-y-6">
          <Card title="File details" icon={FileImage}>
            {file ? (
              <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2.5 text-sm">
                {[
                  ['File name', file.name],
                  ['Dimensions', dims ? `${dims.w} × ${dims.h} px` : 'Reading…'],
                  ['Format', format],
                  ['File size', formatBytes(file.size)],
                ].map(([k, v]) => (
                  <div key={k} className="contents">
                    <dt className="text-mute">{k}</dt>
                    <dd className="break-all font-medium text-ink">{v}</dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="text-sm text-mute">No image selected yet. Name, dimensions, format and size appear here after you choose a file.</p>
            )}
          </Card>

          <Card title="Analysis type" icon={Layers}>
            <div className="grid gap-2.5" role="radiogroup" aria-label="Analysis type">
              {ANALYSIS_TYPES.map((t) => {
                const Icon = TYPE_ICONS[t.icon];
                const active = analysisType === t.key;
                return (
                  <button
                    key={t.key}
                    role="radio"
                    aria-checked={active}
                    onClick={() => setAnalysisType(t.key)}
                    className={`flex items-start gap-3.5 rounded-xl border p-3.5 text-left transition ${
                      active ? 'border-cyan-300/60 bg-gradient-to-r from-electric/15 to-violet-500/10 shadow-glow-cyan' : 'border-line/60 bg-raised/30 hover:border-line'
                    }`}
                  >
                    <div className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${active ? 'bg-cyan-400/20 text-cyan-200' : 'bg-raised text-mute'}`}>
                      <Icon className="h-[18px] w-[18px]" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-ink">{t.label}</p>
                      <p className="mt-0.5 text-xs leading-relaxed text-mute">{t.blurb}</p>
                    </div>
                    <span className={`ml-auto mt-1 h-4 w-4 shrink-0 rounded-full border-2 ${active ? 'border-cyan-300 bg-cyan-300' : 'border-line'}`} />
                  </button>
                );
              })}
            </div>
          </Card>

          <button className="btn-primary w-full py-3.5 text-base" disabled={!file || !dims} onClick={start}>
            Analyze Image <ArrowRight className="h-5 w-5" />
          </button>
          <p className="text-center text-xs text-mute">Your image stays on this computer. Large images are downscaled for analysis; the original is preserved.</p>
        </div>
      </div>
    </>
  );
}
