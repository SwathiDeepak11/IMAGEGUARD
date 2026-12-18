import { AlertTriangle, ArrowRight, BookOpen, Copy, Eraser, GraduationCap, Layers, Scissors, ShieldCheck } from '../components/icons';
import { Card, PageHeader } from '../components/ui';
import { Link } from '../services/router';

const TYPES = [
  { icon: Copy, color: 'text-cyan-300', title: 'Copy-move forgery', text: 'A region is copied and pasted elsewhere in the same image — to duplicate an object, a crowd, or to hide something behind a copy of the background. Because source and copy come from the same photograph, they share noise and lighting, so the tell-tale is the duplication itself.' },
  { icon: Scissors, color: 'text-violet-300', title: 'Image splicing', text: 'Content from a different photograph is inserted. The pasted area arrives with its own sensor noise, compression history, colour balance and lighting, which often disagree with the host image even when the paste looks seamless.' },
  { icon: Eraser, color: 'text-pink-300', title: 'Object removal / inpainting', text: 'An object is deleted and the hole is filled from surrounding pixels. Smooth interpolation leaves a patch with less noise and texture than real camera pixels have. Patch-based fills that copy real texture are far harder to spot.' },
];

const ALGORITHMS = [
  ['ORB + BFMatcher + Lowe ratio', 'Finds near-identical local patches inside one image', 'Fast, handles rotation and moderate scaling', 'Fails on heavy blur or repeated natural patterns'],
  ['RANSAC (similarity transform)', 'Checks that many matches share one geometric transform', 'Removes accidental matches', 'Needs enough keypoints in the copied area'],
  ['Dense verification', 'Compares warped pixels with the original structure', 'Turns sparse matches into a real mask', 'Ignores flat areas by design'],
  ['Error Level Analysis', 'Difference after JPEG re-compression', 'Reveals different compression histories', 'Weak on screenshots, resized or uniformly re-saved images'],
  ['Haar wavelet noise estimate', 'Local sensor-noise level', 'Exposes regions from other cameras / denoised fills', 'Textured areas bias the estimate; JPEG removes noise'],
  ['Gray-edge illuminant', 'Local colour of the light source', 'Catches lighting disagreement', 'Natural scenes legitimately have mixed lighting'],
  ['Laplacian / Canny / LBP', 'Edge sharpness and micro-texture statistics', 'Cheap complementary clues', 'Content-dependent; never conclusive alone'],
  ['DCT energy & SRM-KV residual', 'High-frequency content and noise residual', 'Finds unnaturally smooth patches', 'Needs a measurable noise floor in the image'],
];

const PIPELINE = ['Validate', 'Preprocess', 'Extract features', 'Detect', 'Fuse → heat-map', 'Report'];

export default function About() {
  return (
    <>
      <PageHeader eyebrow="Documentation" title="About IMAGEGUARD AI" subtitle="What image forgery is, how this system looks for it, and — just as important — what it cannot do." />

      <Card title="What is image forgery?" icon={BookOpen} className="mb-6">
        <p className="max-w-3xl text-sm leading-relaxed text-mute sm:text-base">
          Image forgery is the deliberate alteration of a photograph to change what it appears to show. Digital forensics tries to detect such edits without access to
          the original, by looking for traces the editing process leaves behind in the pixels: duplicated content, mismatched noise and compression, inconsistent
          lighting, or areas that are statistically too smooth. No single trace is proof, which is why this system reports <em>clues</em>, shows where they are,
          and names the methods that contributed.
        </p>
      </Card>

      <h2 className="h-section mb-4">Types of manipulation</h2>
      <div className="mb-8 grid gap-5 md:grid-cols-3">
        {TYPES.map(({ icon: Icon, color, title, text }) => (
          <article key={title} className="glass p-5">
            <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-raised/80 ring-1 ring-line"><Icon className={`h-5 w-5 ${color}`} /></div>
            <h3 className="font-display text-lg font-semibold text-ink">{title}</h3>
            <p className="mt-2 text-sm leading-relaxed text-mute">{text}</p>
          </article>
        ))}
      </div>

      <h2 className="h-section mb-4">How the system works</h2>
      <Card className="mb-8">
        <ol className="grid gap-3 md:grid-cols-6">
          {PIPELINE.map((p, i) => (
            <li key={p} className="relative rounded-xl border border-line/60 bg-raised/40 p-3.5 text-center">
              <span className="font-mono text-[11px] text-cyan-300/80">0{i + 1}</span>
              <p className="mt-1 text-sm font-semibold text-ink">{p}</p>
              {i < PIPELINE.length - 1 && <ArrowRight className="absolute -right-3 top-1/2 z-10 hidden h-4 w-4 -translate-y-1/2 text-line md:block" />}
            </li>
          ))}
        </ol>
        <div className="mt-5 grid gap-4 text-sm leading-relaxed text-mute md:grid-cols-3">
          <p><strong className="text-ink">Per-method maps.</strong> Each clue produces a 0–1 suspicion map from a robust z-score (median / MAD) of a block feature, compared with blocks of similar texture, so textured areas are not flagged just for being textured.</p>
          <p><strong className="text-ink">Top-two agreement fusion.</strong> Heat = 0.5 × strongest clue + 0.5 × second strongest. A pixel reaches the default 0.5 threshold only when two independent clues agree.</p>
          <p><strong className="text-ink">Explainable output.</strong> Each highlighted region lists the methods that contributed, and the score is built from region strength, size and method agreement. It is an estimate, not a probability.</p>
        </div>
      </Card>

      <h2 className="h-section mb-4">Algorithms used</h2>
      <Card className="mb-8" pad="p-0">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[44rem] text-sm">
            <thead>
              <tr className="border-b border-line/50 text-left text-xs uppercase tracking-wider text-mute">
                <th className="px-5 py-3 font-semibold">Technique</th><th className="px-3 py-3 font-semibold">What it measures</th><th className="px-3 py-3 font-semibold">Strength</th><th className="px-5 py-3 font-semibold">Weakness</th>
              </tr>
            </thead>
            <tbody>
              {ALGORITHMS.map(([a, b, c, d]) => (
                <tr key={a} className="border-b border-line/30 align-top">
                  <td className="px-5 py-3 font-medium text-ink">{a}</td><td className="px-3 py-3 text-mute">{b}</td><td className="px-3 py-3 text-mute">{c}</td><td className="px-5 py-3 text-mute">{d}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <h2 className="h-section mb-4">System architecture</h2>
      <Card className="mb-8">
        <div className="grid items-stretch gap-3 md:grid-cols-[1fr_auto_1.2fr_auto_1fr]">
          {[
            ['React + Vite', 'Dashboard, canvas image viewer, Recharts, Tailwind', 'from-cyan-400/15'],
            null,
            ['FastAPI', 'REST routes · validation · background analysis · Pydantic schemas', 'from-electric/20'],
            null,
            ['SQLite + files', 'SQLAlchemy investigations · uploads/ · results/ · reports/', 'from-violet-500/15'],
          ].map((b, i) =>
            b ? (
              <div key={i} className={`rounded-xl border border-line/60 bg-gradient-to-br ${b[2]} to-transparent p-4`}>
                <p className="font-display text-base font-semibold text-ink">{b[0]}</p>
                <p className="mt-1 text-xs leading-relaxed text-mute">{b[1]}</p>
              </div>
            ) : (
              <div key={i} className="flex items-center justify-center text-cyan-300"><ArrowRight className="h-5 w-5 rotate-90 md:rotate-0" /></div>
            ),
          )}
        </div>
        <div className="mt-3 rounded-xl border border-line/60 bg-raised/40 p-4">
          <p className="font-display text-base font-semibold text-ink">Forensic engine (inside the backend)</p>
          <p className="mt-1 text-xs leading-relaxed text-mute">preprocessing · copy-move (ORB/RANSAC) · splicing (ELA, noise, illumination, edge, LBP) · object removal (texture, edge, noise, DCT, residual) · heat-map fusion · metadata · PDF report · demonstration generator</p>
        </div>
      </Card>

      <div className="mb-8 grid gap-6 lg:grid-cols-2">
        <Card title="Academic purpose" icon={GraduationCap}>
          <p className="text-sm leading-relaxed text-mute">
            Built as a fifth-semester Computer Graphics and Image Processing mini-project. It demonstrates feature detection and matching, geometric model fitting,
            frequency-domain and statistical image analysis, colour spaces, morphological clean-up, and visualisation — packaged as a complete application with
            persistence, reporting and tests.
          </p>
        </Card>
        <Card title="Known limitations" icon={AlertTriangle}>
          <ul className="space-y-2 text-sm leading-relaxed text-mute">
            {[
              'An authentic-looking result never proves that an image is genuine.',
              'Social-media re-compression, resizing and screenshots erase most clues.',
              'Object removal cannot be reliably detected from one final image by classical analysis alone.',
              'Thresholds are heuristic and tuned on a small set of synthetic and sample images, not a benchmark.',
              'Copy-move cannot say which of two identical regions is the original.',
            ].map((l) => (
              <li key={l} className="flex gap-2.5"><span className="mt-2 h-1 w-3 shrink-0 rounded-full bg-amber-300/80" />{l}</li>
            ))}
          </ul>
        </Card>
      </div>

      <div className="glass flex flex-col items-center gap-3 p-8 text-center">
        <ShieldCheck className="h-8 w-8 text-cyan-300" />
        <p className="max-w-xl text-sm text-mute">See each detector in action on reproducible synthetic examples with a known answer.</p>
        <Link to="/demo" className="btn-primary"><Layers className="h-4 w-4" /> Open the demonstrations</Link>
      </div>
    </>
  );
}
