import { useEffect, useState } from 'react';
import { History, FlaskConical, Info, LayoutDashboard, Menu, ScanSearch, Settings, Upload, X, ArrowRight } from './icons';
import Logo from './Logo';
import { Link, navigate } from '../services/router';

const NAV = [
  { to: '/dashboard', name: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/analyze', name: 'analyze', label: 'Analyze image', icon: ScanSearch, also: ['analyzing'] },
  { to: '/history', name: 'history', label: 'Investigations', icon: History, also: ['results'] },
  { to: '/demo', name: 'demo', label: 'Demonstrations', icon: FlaskConical },
  { to: '/settings', name: 'settings', label: 'Settings', icon: Settings },
  { to: '/about', name: 'about', label: 'About', icon: Info },
];

function NavList({ current, onNavigate }) {
  return (
    <nav className="flex flex-col gap-1">
      {NAV.map((item) => {
        const active = current === item.name || (item.also || []).includes(current);
        const Icon = item.icon;
        return (
          <Link
            key={item.to}
            to={item.to}
            onClick={onNavigate}
            className={`group flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
              active
                ? 'bg-gradient-to-r from-electric/25 to-violet-500/10 text-ink ring-1 ring-electric/40'
                : 'text-mute hover:bg-raised/60 hover:text-ink'
            }`}
          >
            <Icon className={`h-[18px] w-[18px] ${active ? 'text-cyan-300' : 'text-mute group-hover:text-cyan-300'}`} />
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}

export function AppShell({ route, children }) {
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [route.path]);

  return (
    <div className="min-h-screen lg:pl-64">
      {/* desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-line/50 bg-surface/60 p-5 backdrop-blur-xl lg:flex">
        <Link to="/" className="mb-8 mt-1 block">
          <Logo />
        </Link>
        <NavList current={route.name} />
        <div className="mt-auto rounded-2xl border border-line/60 bg-raised/40 p-4">
          <p className="font-display text-sm font-semibold text-ink">Academic project</p>
          <p className="mt-1 text-xs leading-relaxed text-mute">
            Results are algorithmic estimates, not proof. Never treat them as legal evidence.
          </p>
        </div>
      </aside>

      {/* mobile / tablet top bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-line/50 bg-canvas/80 px-4 py-3 backdrop-blur-xl lg:hidden">
        <Link to="/">
          <Logo />
        </Link>
        <div className="flex items-center gap-2">
          <button className="btn-cyan btn-sm" onClick={() => navigate('/analyze')}>
            <Upload className="h-4 w-4" /> Upload
          </button>
          <button className="btn-ghost btn-sm" onClick={() => setOpen(true)} aria-label="Open menu">
            <Menu className="h-4 w-4" />
          </button>
        </div>
      </header>
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <div className="glass absolute inset-y-0 right-0 w-72 animate-fade-up rounded-r-none p-5">
            <div className="mb-6 flex items-center justify-between">
              <Logo compact />
              <button onClick={() => setOpen(false)} aria-label="Close menu" className="text-mute hover:text-ink">
                <X className="h-5 w-5" />
              </button>
            </div>
            <NavList current={route.name} onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}

      <main key={route.path} className="mx-auto w-full max-w-7xl animate-fade-up px-4 py-7 sm:px-6 lg:px-8 lg:py-9">
        {children}
      </main>
    </div>
  );
}

function scrollToId(id) {
  const el = document.getElementById(id);
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

export function LandingNav() {
  const [open, setOpen] = useState(false);
  const go = (id) => {
    setOpen(false);
    scrollToId(id);
  };
  const links = [
    ['features', 'Features'],
    ['how-it-works', 'How it works'],
    ['technology', 'Technology'],
  ];
  return (
    <header className="sticky top-0 z-40 border-b border-line/40 bg-canvas/70 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6 lg:px-8">
        <Link to="/">
          <Logo />
        </Link>
        <nav className="hidden items-center gap-1 md:flex">
          {links.map(([id, label]) => (
            <button key={id} onClick={() => go(id)} className="rounded-lg px-3.5 py-2 text-sm font-medium text-mute transition hover:bg-raised/60 hover:text-ink">
              {label}
            </button>
          ))}
          <Link to="/demo" className="rounded-lg px-3.5 py-2 text-sm font-medium text-mute transition hover:bg-raised/60 hover:text-ink">
            Demo
          </Link>
          <Link to="/about" className="rounded-lg px-3.5 py-2 text-sm font-medium text-mute transition hover:bg-raised/60 hover:text-ink">
            About
          </Link>
        </nav>
        <div className="hidden items-center gap-2 md:flex">
          <Link to="/dashboard" className="btn-ghost btn-sm">
            Dashboard
          </Link>
          <Link to="/analyze" className="btn-primary btn-sm">
            <Upload className="h-4 w-4" /> Upload image
          </Link>
        </div>
        <button className="btn-ghost btn-sm md:hidden" onClick={() => setOpen((o) => !o)} aria-label="Toggle menu">
          {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
        </button>
      </div>
      {open && (
        <div className="animate-fade-up border-t border-line/40 bg-surface/95 px-4 py-3 md:hidden">
          <div className="flex flex-col gap-1">
            {links.map(([id, label]) => (
              <button key={id} onClick={() => go(id)} className="rounded-lg px-3 py-2.5 text-left text-sm font-medium text-mute hover:bg-raised/60 hover:text-ink">
                {label}
              </button>
            ))}
            <Link to="/demo" className="rounded-lg px-3 py-2.5 text-sm font-medium text-mute hover:bg-raised/60 hover:text-ink">Demo</Link>
            <Link to="/dashboard" className="rounded-lg px-3 py-2.5 text-sm font-medium text-mute hover:bg-raised/60 hover:text-ink">Dashboard</Link>
            <Link to="/about" className="rounded-lg px-3 py-2.5 text-sm font-medium text-mute hover:bg-raised/60 hover:text-ink">About</Link>
            <Link to="/analyze" className="btn-primary mt-2">
              Upload image <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
