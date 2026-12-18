/** Animated "forensic scan" illustration for the landing page (pure SVG + CSS, no assets). */
export default function ScanVisual() {
  return (
    <div className="relative mx-auto w-full max-w-xl animate-floaty">
      <div className="absolute -inset-6 rounded-[2rem] bg-gradient-to-tr from-cyan-400/20 via-electric/20 to-violet-500/25 blur-3xl" />
      <div className="glass relative overflow-hidden p-3 shadow-glow">
        <div className="mb-2.5 flex items-center justify-between px-1.5">
          <div className="flex gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
            <span className="h-2.5 w-2.5 rounded-full bg-amber-300/80" />
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
          </div>
          <span className="font-mono text-[10px] uppercase tracking-widest text-mute">forensic-scan // live</span>
        </div>

        <div className="relative overflow-hidden rounded-xl border border-line/60">
          <svg viewBox="0 0 400 270" className="block w-full" role="img" aria-label="Illustration of an image being scanned for duplicated regions">
            <defs>
              <linearGradient id="sv-sky" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor="#1b2a5e" />
                <stop offset="0.6" stopColor="#6d4aa8" />
                <stop offset="1" stopColor="#f0916b" />
              </linearGradient>
              <radialGradient id="sv-heat" cx="0.5" cy="0.5" r="0.5">
                <stop offset="0" stopColor="#ff3d6e" stopOpacity="0.75" />
                <stop offset="0.6" stopColor="#a63df0" stopOpacity="0.35" />
                <stop offset="1" stopColor="#a63df0" stopOpacity="0" />
              </radialGradient>
            </defs>
            <rect width="400" height="270" fill="url(#sv-sky)" />
            <circle cx="300" cy="82" r="30" fill="#ffd9a0" opacity="0.9" />
            <polygon points="0,190 70,120 130,175 200,105 280,185 340,140 400,190 400,270 0,270" fill="#243063" />
            <polygon points="0,215 90,165 170,210 260,160 340,205 400,180 400,270 0,270" fill="#17204a" />
            <rect y="226" width="400" height="44" fill="#0e1633" />
            {/* original tree */}
            <g transform="translate(78 150)">
              <rect x="-4" y="40" width="8" height="30" fill="#3b2a3f" />
              <polygon points="0,-8 -26,44 26,44" fill="#2f7a63" />
              <polygon points="0,-28 -20,18 20,18" fill="#3a9778" />
            </g>
            {/* duplicated tree (copy-move) */}
            <g transform="translate(258 150)">
              <rect x="-4" y="40" width="8" height="30" fill="#3b2a3f" />
              <polygon points="0,-8 -26,44 26,44" fill="#2f7a63" />
              <polygon points="0,-28 -20,18 20,18" fill="#3a9778" />
            </g>
            {/* house */}
            <g transform="translate(160 164)">
              <rect width="54" height="42" fill="#c9a98a" />
              <polygon points="-6,0 27,-26 60,0" fill="#8d3f4d" />
              <rect x="20" y="16" width="14" height="26" fill="#4c2d3c" />
              <rect x="6" y="10" width="10" height="10" fill="#ffe08a" />
            </g>
            {/* match lines between duplicated regions */}
            {[[78, 130, 258, 130], [60, 170, 240, 170], [96, 176, 276, 176], [78, 118, 258, 118]].map(([x1, y1, x2, y2], i) => (
              <g key={i} className="animate-blink" style={{ animationDelay: `${i * 0.35}s` }}>
                <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#22d3ee" strokeWidth="1" strokeDasharray="3 4" />
                <circle cx={x1} cy={y1} r="3" fill="none" stroke="#22d3ee" strokeWidth="1.2" />
                <circle cx={x2} cy={y2} r="3" fill="#22d3ee" />
              </g>
            ))}
            {/* flagged regions */}
            <ellipse cx="258" cy="172" rx="52" ry="58" fill="url(#sv-heat)" />
            <rect x="204" y="108" width="108" height="118" rx="6" fill="none" stroke="#ff4d7d" strokeWidth="1.5" strokeDasharray="6 4" />
            <rect x="24" y="108" width="108" height="118" rx="6" fill="none" stroke="#22d3ee" strokeWidth="1.5" strokeDasharray="6 4" />
            <text x="208" y="102" fill="#ff7a9c" fontSize="9" fontFamily="monospace">REGION 01 // 0.87</text>
            <text x="28" y="102" fill="#67e8f9" fontSize="9" fontFamily="monospace">SOURCE</text>
          </svg>
          {/* corner brackets */}
          {['left-2 top-2 border-l-2 border-t-2', 'right-2 top-2 border-r-2 border-t-2', 'left-2 bottom-2 border-b-2 border-l-2', 'right-2 bottom-2 border-b-2 border-r-2'].map((c) => (
            <span key={c} className={`absolute h-5 w-5 border-cyan-300/80 ${c}`} />
          ))}
          {/* scan line */}
          <div className="pointer-events-none absolute inset-x-0 animate-scan">
            <div className="h-px w-full bg-cyan-300 shadow-[0_0_14px_3px_rgba(34,211,238,0.8)]" />
            <div className="h-10 w-full bg-gradient-to-b from-cyan-300/25 to-transparent" />
          </div>
        </div>

        <div className="mt-3 grid grid-cols-3 gap-2 px-0.5">
          {[
            ['ORB + RANSAC', 'text-cyan-300'],
            ['ELA / NOISE', 'text-violet-300'],
            ['HEAT-MAP', 'text-rose-300'],
          ].map(([t, c]) => (
            <div key={t} className="glass-raised px-2.5 py-2 text-center">
              <p className={`font-mono text-[10px] font-medium uppercase tracking-wider ${c}`}>{t}</p>
              <div className="mx-auto mt-1.5 h-1 w-full overflow-hidden rounded-full bg-line/60">
                <div className="h-full animate-pulse rounded-full bg-gradient-to-r from-cyan-300 to-violet-400" style={{ width: '72%' }} />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
