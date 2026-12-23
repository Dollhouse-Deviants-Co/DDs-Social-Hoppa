import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { applyTheme } from '../theme/applyTheme';
import { SETTINGS_DEFAULTS, loadLocalSettings, saveLocalSettings } from './defaults';

const SettingsContext = createContext(null);

// Holds the live accessibility settings: seeded from local storage, then
// reconciled with the per-user API when a session exists (the API is the
// durable copy; local storage keeps the shell right for signed-out use).
// Every update applies the theme IMMEDIATELY — settings are triable in
// place, never "save, leave, come back".
export function SettingsProvider({ children }) {
  const [settings, setSettings] = useState(loadLocalSettings);

  useEffect(() => {
    applyTheme(settings);
    saveLocalSettings(settings);
  }, [settings]);

  useEffect(() => {
    let cancelled = false;
    fetch('/accessibility/settings')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!cancelled && data?.settings) {
          setSettings({ ...SETTINGS_DEFAULTS, ...data.settings });
        }
      })
      .catch(() => { /* signed out or API down — local settings stand */ });
    return () => { cancelled = true; };
  }, []);

  const updateSettings = useCallback((patch) => {
    setSettings((prev) => {
      const next = { ...prev, ...patch };
      fetch('/accessibility/settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(patch),
      }).catch(() => { /* best effort — local copy already applied */ });
      return next;
    });
  }, []);

  return (
    <SettingsContext.Provider value={{ settings, updateSettings }}>
      {children}
    </SettingsContext.Provider>
  );
}

export function useSettings() {
  const ctx = useContext(SettingsContext);
  if (!ctx) throw new Error('useSettings must be used inside SettingsProvider');
  return ctx;
}
