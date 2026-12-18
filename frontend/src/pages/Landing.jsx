import { useEffect, useState } from 'react';
import { ArrowRight, Binary, Copy, Cpu, Database, Eraser, FileText, Fingerprint, Gauge, Layers, Microscope, Palette, ScanSearch, Scissors, Server, Sparkles, Upload, Zap } from '../components/icons';
import { LandingNav } from '../components/Layout';
import Logo from '../components/Logo';
import ScanVisual from '../components/ScanVisual';
import { Link } from '../services/router';
import { api } from '../services/api';
import { formatDuration } from '../services/format';

const FEATURES = [
  {
    icon: Copy,
    title: 'Copy-Move Detection',
    color: 'from-cyan-400/25 to-electric/10',
    iconColor: 'text-cyan-300',
    text: 'Finds regions that were duplicated inside the same photograph.',
    points: ['ORB keypoints and descriptors', "Lowe's ratio test and spatial filtering", 'RANSAC geometric verification', 'Dense pixel confirmation of the duplicate'],
  },
  {
    icon: Scissors,
    title: 'Image Splicing Detection',
    color: 'from-violet-500/25 to-electric/10',
    iconColor: 'text-violet-300',
    text: 'Looks for areas whose capture and compression history disagrees with the rest of the picture.',
    points: ['Error Level Analysis (ELA)', 'Local noise inconsistency', 'Colour and illumination clues', 'Edge, texture and LBP features'],
  },
  {
    icon: Eraser,
    title: 'Object Removal Detection',
    color: 'from-pink-500/25 to-violet-500/10',
    iconColor: 'text-pink-300',
    text: 'Searches for inpainted patches that are smoother than the image’s own sensor-noise floor.',
    points: ['Texture and edge discontinuity', 'Noise-pattern and DCT frequency analysis', 'High-pass residual energy', 'Honest about its limits'],
  },
];

const STEPS = [
  ['Upload', 'JPG, PNG or WEBP up to 15 MB. The file content is verified, not just the extension.', Upload],
  ['Preprocess', 'Decode, resize large images, convert colour spaces. The original upload is never modified.', Layers],
  ['Extract features', 'ORB keypoints, ELA image, wavelet noise, gradients, LBP and DCT statistics.', Fingerprint],
  ['Detect and fuse', 'Block-wise robust statistics and RANSAC; a pixel is flagged only when two clues agree.', ScanSearch],
  ['Heat-map and report', 'Heat-map, mask, regions and a downloadable PDF with the methods that contributed.', FileText],
];

const TECH = [
  ['FastAPI', 'REST API and background jobs', Server],
  ['OpenCV', 'ORB, RANSAC, filtering, inpainting', Microscope],
  ['NumPy · SciPy', 'Statistics, DCT, wavelets', Binary],
  ['scikit-image', 'Local Binary Patterns', Cpu],
  ['SQLite · SQLAlchemy', 'Persistent investigation history', Database],
  ['ReportLab', 'Professional PDF reports', FileText],
  ['React · Vite', 'Interactive dashboard', Zap],
  ['Tailwind · Recharts', 'Design system and charts', Palette],
];

function LiveStats() {
  const [stats, setStats] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    api
      .dashboard()
      .then(setStats)
      .catch(() => setFailed(true));
  }, []);

  const empty = stats && stats.total_analyzed === 0;
  const items = stats
    ? [
        ['Images analysed', stats.total_analyzed],
        ['Suspicious indicators', stats.potentially_manipulated],
        ['Authentic-looking', stats.authentic_looking],
        ['Average analysis time', stats.average_duration_seconds != null ? formatDuration(stats.average_duration_seconds) : '—'],
      ]
    : [];

  return (
    <div className="glass grid gap-px overflow-hidden p-0 sm:grid-cols-2 lg:grid-cols-4">
      {!stats &&
        !failed &&
        [0, 1, 2, 3].map((i) => (
          <div key={i} className="p-6">
            <div className="skeleton h-9 w-20" />
            <div className="skeleton mt-3 h-3 w-28" />
          </div>
        ))}
      {failed && (
        <p className="p-6 text-sm text-mute sm:col-span-2 lg:col-span-4">
          Live statistics appear here once the backend is running. Start it with START_PROJECT.bat.
        </p>
      )}
      {items.map(([label, value]) => (
        <div key={label} className="p-6">
          <p className="font-display text-4xl font-semibold tracking-tight grad-text">{value}</p>
          <p className="mt-1 text-xs font-semibold uppercase tracking-wider text-mute">{label}</p>
        </div>
      ))}
      {empty && (
        <p className="border-t border-line/50 p-4 text-sm text-mute sm:col-span-2 lg:col-span-4">
          These figures are computed from your own investigation history. Nothing has been analysed yet —{' '}
          <Link to="/analyze" className="font-semibold text-cyan-300 hover:underline">
            run your first analysis
          </Link>
          .
        </p>
      )}
    </div>
  );
}

export default function Landing() {
  const scrollTo = (id) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  return (
    <div className="min-h-screen">
      <LandingNav />

      <section className="relative overflow-hidden">
        <div className="grid-bg pointer-events-none absolute inset-0 opacity-40 [mask-image:radial-gradient(ellipse_at_top,black,transparent_70%)]" />
        <div className="relative mx-auto grid max-w-7xl items-center gap-12 px-4 pb-16 pt-14 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:gap-8 lg:px-8 lg:pb-24 lg:pt-20">
          <div className="animate-fade-up">
            <span className="chip mb-6 border-cyan-300/30 bg-cyan-400/10 text-cyan-200">
              <Sparkles className="h-3.5 w-3.5" /> AI-assisted digital image forensics
            </span>
            <h1 className="font-display text-5xl font-bold leading-[1.04] tracking-tight text-ink sm:text-6xl lg:text-[4.25rem]">
              Uncover the Truth <span className="grad-text">Behind Every Pixel.</span>
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-relaxed text-mute">
              IMAGEGUARD AI examines a photograph for copy-move duplication, spliced objects and inpainted removals, then shows you
              exactly where it looked suspicious — with a heat-map, a mask and a forensic report. It estimates; it never claims certainty.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              <Link to="/analyze" className="btn-primary px-6 py-3 text-base">
                <Upload className="h-5 w-5" /> Upload Image
              </Link>
              <button onClick={() => scrollTo('features')} className="btn-ghost px-6 py-3 text-base">
                Explore Features <ArrowRight className="h-5 w-5" />
              </button>
            </div>
            <ul className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-sm text-mute">
              {['Runs entirely on your computer', 'No GPU required', 'Open, explainable algorithms'].map((t) => (
                <li key={t} className="flex items-center gap-2">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  {t}
                </li>
              ))}
            </ul>
          </div>
          <ScanVisual />
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <LiveStats />
      </section>

      <section id="features" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-24 sm:px-6 lg:px-8">
        <p className="mb-2 font-mono text-xs uppercase tracking-[0.22em] text-cyan-300/80">Detection engine</p>
        <h2 className="h-section max-w-2xl">Three families of manipulation, one investigation</h2>
        <div className="mt-10 grid gap-5 md:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, text, points, color, iconColor }) => (
            <article key={title} className="glass group relative overflow-hidden p-6 transition duration-300 hover:-translate-y-1 hover:border-cyan-300/40 hover:shadow-glow">
              <div className={`absolute inset-0 bg-gradient-to-br ${color} opacity-0 transition duration-300 group-hover:opacity-100`} />
              <div className="relative">
                <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-xl bg-raised/80 ring-1 ring-line">
                  <Icon className={`h-6 w-6 ${iconColor}`} />
                </div>
                <h3 className="font-display text-xl font-semibold text-ink">{title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-mute">{text}</p>
                <ul className="mt-5 space-y-2 text-sm text-ink/90">
                  {points.map((p) => (
                    <li key={p} className="flex items-start gap-2.5">
                      <span className="mt-2 h-1 w-3 shrink-0 rounded-full bg-gradient-to-r from-cyan-300 to-violet-400" />
                      {p}
                    </li>
                  ))}
                </ul>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section id="how-it-works" className="scroll-mt-24 border-y border-line/40 bg-surface/30 py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <p className="mb-2 font-mono text-xs uppercase tracking-[0.22em] text-cyan-300/80">How it works</p>
          <h2 className="h-section max-w-2xl">From upload to evidence in five real stages</h2>
          <p className="mt-3 max-w-2xl text-mute">The progress screen mirrors these stages as the server actually executes them — nothing on it is simulated.</p>
          <ol className="mt-12 grid gap-4 md:grid-cols-5">
            {STEPS.map(([title, text, Icon], i) => (
              <li key={title} className="glass relative p-5">
                <span className="font-mono text-xs text-cyan-300/80">0{i + 1}</span>
                <div className="my-3 flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-br from-electric/30 to-violet-500/20 ring-1 ring-line">
                  <Icon className="h-5 w-5 text-cyan-200" />
                </div>
                <h3 className="font-display text-base font-semibold text-ink">{title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-mute">{text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section id="technology" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-24 sm:px-6 lg:px-8">
        <p className="mb-2 font-mono text-xs uppercase tracking-[0.22em] text-cyan-300/80">Technology stack</p>
        <h2 className="h-section max-w-2xl">Classical computer vision, engineered properly</h2>
        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {TECH.map(([name, role, Icon]) => (
            <div key={name} className="glass flex items-center gap-4 p-4">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-raised/80 ring-1 ring-line">
                <Icon className="h-5 w-5 text-cyan-300" />
              </div>
              <div className="min-w-0">
                <p className="font-display text-sm font-semibold text-ink">{name}</p>
                <p className="truncate text-xs text-mute">{role}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-5xl px-4 pb-24 sm:px-6 lg:px-8">
        <div className="glass relative overflow-hidden p-10 text-center shadow-glow">
          <div className="absolute inset-0 bg-gradient-to-br from-electric/20 via-transparent to-violet-500/20" />
          <div className="relative">
            <Gauge className="mx-auto h-9 w-9 text-cyan-300" />
            <h2 className="mt-4 font-display text-3xl font-semibold text-ink">Ready to inspect an image?</h2>
            <p className="mx-auto mt-3 max-w-xl text-mute">Try the synthetic demonstrations first to see what each detector can — and cannot — see.</p>
            <div className="mt-7 flex flex-wrap justify-center gap-3">
              <Link to="/analyze" className="btn-primary px-6 py-3">
                <Upload className="h-5 w-5" /> Upload Image
              </Link>
              <Link to="/demo" className="btn-ghost px-6 py-3">
                Try a demonstration
              </Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-line/40 bg-surface/40">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 px-4 py-8 sm:px-6 md:flex-row md:items-center md:justify-between lg:px-8">
          <Logo />
          <p className="max-w-2xl text-xs leading-relaxed text-mute">
            IMAGEGUARD AI is an academic Computer Graphics &amp; Image Processing mini-project. Results are algorithmic estimates, not proof, and must
            never be used as legal or investigative evidence without expert verification.
          </p>
        </div>
      </footer>
    </div>
  );
}
