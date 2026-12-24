import { useCallback, useEffect, useState } from 'react';
import { t } from '../i18n';
import Tooltip from './Tooltip';

// Preset gallery (Batch 2): the three April-2026 persona templates as
// PLAN.md §4 preset recipes. Picking one writes a real persona version
// on the same rulers the quiz scores (POST /presets/<slug>/apply) —
// door two of three into the same Jax.
const DIM_LABELS = {
  boldness: 'Boldness', warmth: 'Warmth', drive: 'Drive',
  steadiness: 'Steadiness', curiosity: 'Curiosity',
  straightness: 'Straightness', heat: 'Heat', humor: 'Humor',
  community_focus: 'Community focus', cadence: 'Cadence',
};

function PresetCard({ preset, onApplied }) {
  const [busy, setBusy] = useState(false);
  const [applied, setApplied] = useState(false);
  const [error, setError] = useState(null);

  const apply = async () => {
    setBusy(true); setError(null);
    try {
      const r = await fetch(`/presets/${preset.slug}/apply`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      if (!r.ok) throw new Error('apply');
      setApplied(true);
      onApplied?.();
    } catch {
      setError(t('street.error'));
    } finally { setBusy(false); }
  };

  return (
    <article className="preset-card">
      <h3>{preset.name}</h3>
      <p className="settings-note">{preset.voice_pack.tone}</p>
      <p>{preset.voice_pack.logic_style}</p>
      <ul className="dim-list">
        {Object.entries(preset.dimension_settings).map(([dim, value]) => (
          <li key={dim} className="dim-row">
            <span className="dim-name">{DIM_LABELS[dim] || dim}</span>
            <span className="dim-bar" aria-hidden="true">
              <span className="dim-fill" style={{ width: `${Math.round(value * 100)}%` }} />
            </span>
            <span className="dim-value">{Math.round(value * 100)}%</span>
          </li>
        ))}
      </ul>
      <p className="preset-look">{preset.presentation.look}</p>
      {preset.sample_lines.slice(0, 2).map((s) => (
        <blockquote key={s.context} className="preset-line">
          “{s.line}”
        </blockquote>
      ))}
      <div className="preset-rules">
        <div>
          <h4>{t('presets.do')}</h4>
          <ul>{preset.rules.do.map((r) => <li key={r}>{r}</li>)}</ul>
        </div>
        <div>
          <h4>{t('presets.dont')}</h4>
          <ul>{preset.rules.dont.map((r) => <li key={r}>{r}</li>)}</ul>
        </div>
      </div>
      <Tooltip label={t('presets.intro')}>
        <button type="button" className="plate-button" onClick={apply} disabled={busy}>
          {t('presets.apply')}
        </button>
      </Tooltip>
      {applied && <p role="status">{t('presets.applied')}</p>}
      {error && <p role="alert">{error}</p>}
    </article>
  );
}

export default function PresetGallery() {
  const [presets, setPresets] = useState(null);
  const [signedOut, setSignedOut] = useState(false);

  const load = useCallback(async () => {
    try {
      const r = await fetch('/presets');
      if (r.status === 401) { setSignedOut(true); return; }
      if (r.ok) setPresets((await r.json()).presets || []);
    } catch { /* API down — empty state stands */ }
  }, []);

  useEffect(() => { load(); }, [load]);

  return (
    <section aria-label={t('presets.title')}>
      <h2>{t('presets.title')}</h2>
      <p>{t('presets.intro')}</p>
      {signedOut && <p>{t('presets.signin')}</p>}
      <div className="preset-grid">
        {(presets || []).map((p) => (
          <PresetCard key={p.slug} preset={p} />
        ))}
      </div>
    </section>
  );
}
