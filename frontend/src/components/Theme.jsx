import { createContext, useContext, useEffect, useState } from 'react';

export const THEMES = [
  { key: 'midnight', label: 'Midnight navy', description: 'Deep navy with electric blue and cyan accents (default).', swatch: ['#070B16', '#2F6BFF', '#22D3EE'] },
  { key: 'charcoal', label: 'Deep charcoal', description: 'Neutral charcoal with teal and blue accents.', swatch: ['#0B0C0F', '#3B82F6', '#2DD4BF'] },
  { key: 'violet', label: 'Violet night', description: 'Indigo-violet base with magenta accents.', swatch: ['#0A0718', '#8B5CF6', '#E879F9'] },
];

const ThemeContext = createContext({ theme: 'midnight', setTheme: () => {} });

export function ThemeProvider({ children }) {
  const [theme, setThemeState] = useState(() => {
    try {
      const saved = localStorage.getItem('imageguard-theme');
      return THEMES.some((t) => t.key === saved) ? saved : 'midnight';
    } catch {
      return 'midnight';
    }
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  const setTheme = (key) => {
    setThemeState(key);
    try {
      localStorage.setItem('imageguard-theme', key);
    } catch {
      /* storage may be unavailable (private mode) - the theme still applies for this session */
    }
  };

  return <ThemeContext.Provider value={{ theme, setTheme }}>{children}</ThemeContext.Provider>;
}

export const useTheme = () => useContext(ThemeContext);
