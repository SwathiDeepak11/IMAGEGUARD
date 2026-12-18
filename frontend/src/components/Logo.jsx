export function LogoMark({ size = 34 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <linearGradient id="lg-mark" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#22D3EE" />
          <stop offset="0.55" stopColor="#2F6BFF" />
          <stop offset="1" stopColor="#8B5CF6" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="16" fill="rgba(11,18,36,0.9)" />
      <path d="M32 8 14 15v14c0 12 7.6 20.6 18 25 10.4-4.4 18-13 18-25V15L32 8z" fill="none" stroke="url(#lg-mark)" strokeWidth="4" strokeLinejoin="round" />
      <circle cx="32" cy="30" r="6" fill="url(#lg-mark)" />
      <path d="M20 30h24" stroke="#22D3EE" strokeWidth="2" strokeLinecap="round" opacity="0.8" />
    </svg>
  );
}

export default function Logo({ compact = false }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <LogoMark />
      {!compact && (
        <span className="font-display text-lg font-bold tracking-wide text-ink">
          IMAGEGUARD<span className="grad-text"> AI</span>
        </span>
      )}
    </span>
  );
}
