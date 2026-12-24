import { useState } from 'react';
import { loadLocale, t } from './i18n';
import { SettingsProvider } from './settings/SettingsContext';
import Dashboard from './components/Dashboard';
import PresetGallery from './components/PresetGallery';
import SettingsPanel from './components/SettingsPanel';
import Tooltip from './components/Tooltip';

// Shell: Batch 2 puts the dashboard up front — Feed, Heat, Waiting On
// You, Compose, Your Posts, Your Day, and the one Jax — over a subdued
// marbling background with dark plates. Identity/presentation choice
// lives in Settings, never on the dashboard (VISUAL-REVIEW rule).
function Shell() {
  const locale = loadLocale('en');
  const [view, setView] = useState('dashboard');
  return (
    <div className="shell" dir={locale.dir}>
      <header className="shell-header">
        <h1>
          <span className="metal-text">DD's - Social</span>{' '}
          <span className="glow-pink">Hoppa'</span>™
        </h1>
        <p>{t('app.tagline')}</p>
      </header>
      <nav className="shell-nav" aria-label="Main views">
        <Tooltip label={t('nav.dashboard.tip')}>
          <button type="button" aria-pressed={view === 'dashboard'}
            onClick={() => setView('dashboard')}>{t('nav.dashboard')}</button>
        </Tooltip>
        <Tooltip label={t('nav.personas.tip')}>
          <button type="button" aria-pressed={view === 'personas'}
            onClick={() => setView('personas')}>{t('nav.personas')}</button>
        </Tooltip>
        <Tooltip label="Sensory Suite settings — try every change in place, at actual size.">
          <button type="button" aria-pressed={view === 'settings'}
            onClick={() => setView('settings')}>{t('nav.accessibility')}</button>
        </Tooltip>
      </nav>
      <main className="shell-main">
        {view === 'dashboard' && <Dashboard />}
        {view === 'personas' && <PresetGallery />}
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
