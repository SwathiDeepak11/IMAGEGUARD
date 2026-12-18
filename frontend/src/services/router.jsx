import { useEffect, useState } from 'react';

// Tiny hash router: URLs look like  http://localhost:5173/#/results/IG-1234567890
const ROUTES = [
  { name: 'landing', pattern: /^\/?$/ },
  { name: 'dashboard', pattern: /^\/dashboard\/?$/ },
  { name: 'analyze', pattern: /^\/analyze\/?$/ },
  { name: 'analyzing', pattern: /^\/analyzing\/([^/]+)\/?$/, keys: ['id'] },
  { name: 'results', pattern: /^\/results\/([^/]+)\/?$/, keys: ['id'] },
  { name: 'history', pattern: /^\/history\/?$/ },
  { name: 'demo', pattern: /^\/demo\/?$/ },
  { name: 'settings', pattern: /^\/settings\/?$/ },
  { name: 'about', pattern: /^\/about\/?$/ },
];

export function matchRoute(hash) {
  const raw = (hash || '').replace(/^#/, '') || '/';
  const [path] = raw.split('?');
  for (const r of ROUTES) {
    const m = path.match(r.pattern);
    if (m) {
      const params = {};
      (r.keys || []).forEach((k, i) => {
        params[k] = decodeURIComponent(m[i + 1]);
      });
      return { name: r.name, params, path };
    }
  }
  return { name: 'notfound', params: {}, path };
}

export function useRoute() {
  const [route, setRoute] = useState(() => matchRoute(window.location.hash));
  useEffect(() => {
    const onChange = () => {
      setRoute(matchRoute(window.location.hash));
      window.scrollTo({ top: 0 });
    };
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);
  return route;
}

export function navigate(to) {
  window.location.hash = to.startsWith('#') ? to : `#${to}`;
}

export function Link({ to, children, className = '', onClick, ...rest }) {
  return (
    <a
      href={`#${to}`}
      className={className}
      onClick={(e) => {
        if (onClick) onClick(e);
      }}
      {...rest}
    >
      {children}
    </a>
  );
}
