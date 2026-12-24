import { useEffect, useState } from 'react';
import { t } from '../i18n';
import { SCENE_OPTIONS, loadScene, saveScene, sceneLabel } from '../settings/scene';

// Identity + scene settings (Batch 2 addendum). The identity list is
// the user's own "I identify as" — a labeled selection with an art
// SLOT per choice (placeholder tiles; the real art drops in later —
// nothing here fabricates an image) and a self-describe free-text
// option. It lives in SETTINGS, never on the dashboard, and is never
// inferred from quiz answers. The scene stub stores a scene_key;
// per-country scene art is a later content task.
const IDENTITIES = [
  'male', 'female', 'trans-male', 'trans-female', 'non-binary',
  'gender-fluid', 'agender', 'ambiguous', 'self-describe',
];

export function IdentityPicker() {
  const [choice, setChoice] = useState(null);
  const [detail, setDetail] = useState('');
  const [signedOut, setSignedOut] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetch('/persona/presentation')
      .then((r) => {
        if (r.status === 401) { if (!cancelled) setSignedOut(true); return null; }
        return r.ok ? r.json() : null;
      })
      .then((data) => {
        if (!cancelled && data) {
          setChoice(data.presentation);
          setDetail(data.presentation_detail || '');
        }
      })
      .catch(() => { /* API down — picker stays unset */ });
    return () => { cancelled = true; };
  }, []);

  const save = async (value, text) => {
    setError(null); setSaved(false);
    try {
      const r = await fetch('/persona/presentation', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          presentation: value,
          presentation_detail: value === 'self-describe' ? text : undefined,
        }),
      });
      if (!r.ok) {
        const body = await r.json().catch(() => ({}));
        throw new Error(body.error || 'save');
      }
      setChoice(value);
      setSaved(true);
    } catch (e) {
      setError(e.message === 'save' ? t('street.error') : e.message);
    }
  };

  if (signedOut) {
    return (
      <div className="settings-subsection">
        <h3>{t('settings.identity.title')}</h3>
        <p>{t('settings.identity.signin')}</p>
      </div>
    );
  }

  return (
    <div className="settings-subsection">
      <h3>{t('settings.identity.title')}</h3>
      <p className="settings-note">{t('settings.identity.note')}</p>
      <div className="identity-grid" role="radiogroup" aria-label={t('settings.identity.title')}>
        {IDENTITIES.map((key) => (
          <button key={key} type="button" role="radio"
            aria-checked={choice === key}
            className={`identity-tile${choice === key ? ' identity-tile-on' : ''}`}
            onClick={() => { if (key !== 'self-describe') save(key); else setChoice(key); }}>
            <span className="identity-art" aria-hidden="true">
              <span className="identity-art-note">{t('settings.identity.art_slot')}</span>
            </span>
            <span className="identity-label">{t(`settings.identity.${key}`)}</span>
          </button>
        ))}
      </div>
      {choice === 'self-describe' && (
        <form className="identity-detail" onSubmit={(e) => { e.preventDefault(); save('self-describe', detail); }}>
          <label>
            {t('settings.identity.detail_prompt')}{' '}
            <input type="text" value={detail} maxLength={120}
              onChange={(e) => setDetail(e.target.value)} />
          </label>
          <button type="submit" disabled={!detail.trim()}>
            {t('common.save')}
          </button>
        </form>
      )}
      {saved && <p role="status">{t('settings.identity.saved')}</p>}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}

export function ScenePicker() {
  const [scene, setSceneState] = useState(loadScene);
  const pick = (key) => { saveScene(key); setSceneState(key); };
  return (
    <div className="settings-subsection">
      <h3>{t('settings.scene.title')}</h3>
      <p className="settings-note">{t('settings.scene.note')}</p>
      <label className="setting">
        <span>{t('jax.scene.label')} — {sceneLabel(scene, t)}</span>
        <select value={scene} onChange={(e) => pick(e.target.value)}>
          {SCENE_OPTIONS.map((opt) => (
            <option key={opt.key} value={opt.key} disabled={opt.disabled}>
              {(opt.labelKey ? t(opt.labelKey) : opt.name)}
              {opt.disabled ? ` — ${t('settings.scene.coming')}` : ''}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
