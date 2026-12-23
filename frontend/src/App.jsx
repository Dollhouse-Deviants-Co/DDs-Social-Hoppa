import { useState } from 'react';
import { loadLocale, t } from './i18n';
import { SettingsProvider } from './settings/SettingsContext';
import SettingsPanel from './components/SettingsPanel';
import Tooltip from './components/Tooltip';

// Shell: Batch 0 proved the build + i18n; Batch 1.75 lays the base
// layer — Sensory Suite settings with an in-place live test area, theme
// tokens + typed palettes, fast tooltips, large resizable scrollbars.
// The product dashboard (Jax, heat map, composer) is Batch 2+.
function Shell() {
  const locale = loadLocale('en');
  const [view, setView] = useState('home');
  return (
    <div className="shell" dir={locale.dir}>
      <header className="shell-header">
        <h1><span className="glow-pink">{t('app.name')}</span>™</h1>
        <p>{t('app.tagline')}</p>
      </header>
      <nav className="shell-nav" aria-label="Shell views">
        <Tooltip label="The shell home — Jax and the dashboard arrive in Batch 2.">
          <button type="button" aria-pressed={view === 'home'}
            onClick={() => setView('home')}>Home</button>
        </Tooltip>
        <Tooltip label="Sensory Suite settings — try every change in place, at actual size.">
          <button type="button" aria-pressed={view === 'settings'}
            onClick={() => setView('settings')}>Accessibility</button>
        </Tooltip>
      </nav>
      <main className="shell-main">
        {view === 'home' && <p>{t('shell.batch')}</p>}
        {view === 'settings' && <SettingsPanel />}
      </main>
      <footer className="shell-footer">{t('app.byline')}</footer>
    </div>
  );
}

export default function App() {
  return (
    <SettingsProvider>
      <Shell />
    </SettingsProvider>
  );
}
