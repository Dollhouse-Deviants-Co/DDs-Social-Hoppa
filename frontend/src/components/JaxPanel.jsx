import { useCallback, useEffect, useState } from 'react';
import { t } from '../i18n';
import { loadScene, sceneLabel } from '../settings/scene';
import Tooltip from './Tooltip';

// Jax ambient panel — ONE Jax per screen (VISUAL-REVIEW rule): a single
// silhouette treatment, the current stance, and the persona read from
// /quiz/profile. No persona yet → the dip-your-toes quiz runs right here
// (about ten answers forms a working Jax; no gate, no finish line).
const STANCES = [
  { key: 'as_i_am', label: 'As I am', lens: 'actual' },
  { key: 'as_i_was', label: 'As I was', lens: 'past' },
  { key: 'want_to_be_seen', label: 'As I want to be seen', lens: 'ideal' },
  { key: 'should_be_seen', label: 'As I should be seen', lens: 'ought' },
];

// The persona blend short-name (read-only this batch): the persona's
// top descriptors from its behavior hints — high-band dimensions in
// score order, plus the humor style — falling back to the top-scoring
// dimensions, then to stance label + confidence label. The full stack
// stays the true record in the dimension list below; this is the
// short name only. Stance-gap comparison stays Batch 5.
function blendName(profile) {
  if (!profile) return null;
  const hints = profile.behavior_hints || {};
  const scored = Object.entries(profile.dimensions || {})
    .filter(([, e]) => e.score !== null)
    .sort((a, b) => b[1].score - a[1].score);
  let names = scored
    .filter(([dim]) => hints[dim]?.band === 'high')
    .slice(0, 3)
    .map(([dim]) => DIM_LABELS[dim] || dim);
  if (names.length === 0) {
    names = scored.slice(0, 2).map(([dim]) => DIM_LABELS[dim] || dim);
  }
  if (hints.humor_style) {
    names.push(hints.humor_style[0].toUpperCase() + hints.humor_style.slice(1));
  }
  if (names.length > 0) return names.join(' · ');
  const conf = scored[0]?.[1]?.confidence_label || 'Getting a feel';
  return `${profile.label} · ${conf}`;
}

const DIM_LABELS = {
  boldness: 'Boldness', warmth: 'Warmth', drive: 'Drive',
  steadiness: 'Steadiness', curiosity: 'Curiosity',
  straightness: 'Straightness', heat: 'Heat', humor: 'Humor',
  community_focus: 'Community focus', cadence: 'Cadence',
};

// One Jax: a single silhouette mark (ears up, head) drawn once and
// reused as-is wherever Jax appears on this screen — never a second,
// different bunny.
export function JaxMark({ size = 84 }) {
  return (
    <svg className="jax-mark" width={size} height={size} viewBox="0 0 100 100"
      role="img" aria-label="Jax silhouette">
      <ellipse cx="35" cy="26" rx="9" ry="24" transform="rotate(-8 35 26)" />
      <ellipse cx="65" cy="26" rx="9" ry="24" transform="rotate(8 65 26)" />
      <circle cx="50" cy="66" r="27" />
    </svg>
  );
}

function QuizRunner({ stance, onProgress }) {
  const [run, setRun] = useState(null);
  const [items, setItems] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const loadItems = useCallback(async () => {
    const r = await fetch(`/quiz/next-items?stance=${stance}&count=5`);
    if (!r.ok) throw new Error('next-items');
    const data = await r.json();
    setItems(data.items || []);
  }, [stance]);

  const start = async () => {
    setBusy(true); setError(null);
    try {
      const r = await fetch('/quiz/runs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ stance }),
      });
      if (!r.ok) throw new Error('runs');
      setRun(await r.json());
      await loadItems();
    } catch {
      setError(t('street.error'));
    } finally { setBusy(false); }
  };

  const answer = async (item, response) => {
    setBusy(true); setError(null);
    try {
      const r = await fetch('/quiz/answers', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ item_id: item.id, stance, response }),
      });
      if (!r.ok && r.status !== 409) throw new Error('answers');
      const rest = items.filter((i) => i.id !== item.id);
      setItems(rest);
      onProgress();
      if (rest.length === 0) await loadItems();
    } catch {
      setError(t('street.error'));
    } finally { setBusy(false); }
  };

  if (!run) {
    return (
      <button type="button" className="plate-button" onClick={start} disabled={busy}>
        {t('jax.start_quiz')}
      </button>
    );
  }
  return (
    <div className="quiz-runner">
      <p className="settings-note">{run.intro}</p>
      {items.length === 0 && <p>{t('jax.formed')}</p>}
      {items.slice(0, 1).map((item) => (
        <div key={item.id} className="quiz-item">
          <p className="quiz-text">{item.text}</p>
          <p className="settings-note">{run.scale?.prompt}</p>
          <div className="quiz-scale" role="group" aria-label={item.text}>
            {[1, 2, 3, 4, 5].map((n) => (
              <Tooltip key={n} label={run.scale?.labels?.[String(n)] || String(n)}>
                <button type="button" disabled={busy} onClick={() => answer(item, n)}>
                  {n}
                </button>
              </Tooltip>
            ))}
          </div>
          <div className="quiz-scale-labels">
            <span>{run.scale?.labels?.['1']}</span>
            <span>{run.scale?.labels?.['5']}</span>
          </div>
        </div>
      ))}
      {items.length > 0 && (
        <button type="button" className="plate-button plate-button-quiet"
          onClick={() => { setRun(null); onProgress(); }}>
          {t('jax.done_for_now')}
        </button>
      )}
      <p className="settings-note">{run.disclaimer}</p>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}

// The fur line: Jax's chosen appearance named in plain text from the
// labels the backend serves (real rabbit coats) — e.g. "White —
// ruby-eyed (albino) · Self (solid, one color) · Ruby red eyes".
// Heterochromia is named, never smoothed over: "Eyes: left Blue,
// right Ruby red — two different colors". Text only this batch; the
// art renders against these same fields.
function furLine(appearance, options) {
  if (!appearance || !options) return null;
  const label = (field) =>
    options[field]?.find((o) => o.value === appearance[field])?.label
    || appearance[field];
  const eyeLabel = (field) =>
    options.eye_color?.find((o) => o.value === appearance[field])?.label
    || appearance[field];
  const markings = appearance.markings === 'none'
    ? null : label('markings');
  const eyes = appearance.heterochromia
    ? `${t('jax.eyes_label')}: ${t('jax.eye_left')} ${eyeLabel('eye_color_left')}, `
      + `${t('jax.eye_right')} ${eyeLabel('eye_color_right')} — ${t('jax.eyes_two_colors')}`
    : `${label('eye_color')} ${t('jax.eyes_suffix')}`;
  return [
    label('fur_base'),
    label('fur_pattern'),
    markings,
    eyes,
  ].filter(Boolean).join(' · ');
}

// The body line (Add run 2): the chosen body & device items named in
// plain language, ONLY when something is non-default — e.g. "Power
// wheelchair · Cochlear implant, left · Lop ears". All-default →
// null, nothing rendered. Descriptive, never preachy: it just says
// what the user's Jax carries, in the words they picked it by.
function bodyLine(appearance, options) {
  if (!appearance || !options) return null;
  const label = (field) =>
    options[field]?.find((o) => o.value === appearance[field])?.label
    || appearance[field];
  const parts = [];
  if (appearance.mobility_aid !== 'none') parts.push(label('mobility_aid'));
  if (appearance.limb_difference !== 'none') {
    parts.push(label('limb_difference'));
  }
  // Add run 4: amputation levels are named specifically — limb, side,
  // and level ("Left arm amputation: below the elbow") — never
  // blurred into the limb difference or an "and more". Specificity
  // is the showcase rule in words.
  for (const field of ['amputation_arm_left', 'amputation_arm_right',
    'amputation_leg_left', 'amputation_leg_right']) {
    if (appearance[field] !== 'none') {
      parts.push(`${t(`jax.${field}`)}: ${label(field).toLowerCase()}`);
    }
  }
  if (appearance.arm_position !== 'natural') {
    parts.push(label('arm_position'));
  }
  // Add run 5: one-sided weakness and the limp arm, named plainly
  // ("Left-side weakness (stroke)", "Right arm, limp"). The facial
  // line appears ONLY when the user chose subtle / shown — at
  // not_shown nothing renders, because the face is their call alone.
  if (appearance.hemiparesis !== 'none') {
    parts.push(t(`jax.hemiparesis_${appearance.hemiparesis}`));
  }
  if (appearance.arm_limp_left) parts.push(t('jax.arm_limp_left'));
  if (appearance.arm_limp_right) parts.push(t('jax.arm_limp_right'));
  if (appearance.facial_droop !== 'not_shown') {
    parts.push(
      `${t('jax.facial_droop')}: ${label('facial_droop').toLowerCase()}`);
  }
  if (appearance.vision_presentation !== 'sighted') {
    parts.push(label('vision_presentation'));
  }
  const hLabel = (field) =>
    options.hearing_left?.find((o) => o.value === appearance[field])?.label
    || appearance[field];
  const { hearing_left: hl, hearing_right: hr } = appearance;
  if (hl !== 'none' && hl === hr) {
    parts.push(`${hLabel('hearing_left')}, ${t('jax.side_both')}`);
  } else {
    if (hl !== 'none') {
      parts.push(`${hLabel('hearing_left')}, ${t('jax.side_left')}`);
    }
    if (hr !== 'none') {
      parts.push(`${hLabel('hearing_right')}, ${t('jax.side_right')}`);
    }
  }
  if (appearance.ears !== 'upright') parts.push(label('ears'));
  if (appearance.down_syndrome_features) parts.push(t('jax.down_syndrome'));
  // Add run 3: corrective items, prosthetics, communication aid,
  // assistance dog, and the extra-devices list — named plainly, in
  // modern respectful wording, only when chosen.
  if (appearance.dental !== 'none') parts.push(label('dental'));
  if (appearance.corrective_eyewear !== 'none') {
    parts.push(label('corrective_eyewear'));
  }
  for (const field of ['prosthetic_arm_left', 'prosthetic_arm_right',
    'prosthetic_leg_left', 'prosthetic_leg_right']) {
    if (appearance[field] !== 'none') parts.push(t(`jax.${field}`));
  }
  if (appearance.communication_aid !== 'none') {
    parts.push(label('communication_aid'));
  }
  if (appearance.assistance_dog) parts.push(t('jax.assistance_dog'));
  for (const slug of appearance.extra_devices || []) {
    const opt = options.extra_devices?.find((o) => o.value === slug);
    parts.push(opt?.label || slug);
  }
  return parts.length > 0 ? parts.join(' · ') : null;
}

export default function JaxPanel() {
  const [stance, setStance] = useState('as_i_am');
  const [profile, setProfile] = useState(null);
  const [signedOut, setSignedOut] = useState(false);
  const [scene, setScene] = useState(loadScene);
  const [appearance, setAppearance] = useState(null);
  const [appearanceOptions, setAppearanceOptions] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetch('/persona/appearance')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!cancelled && data) {
          setAppearance(data.appearance);
          setAppearanceOptions(data.options);
        }
      })
      .catch(() => { /* API down — no fur line */ });
    return () => { cancelled = true; };
  }, []);

  // The scene choice lives in Settings; re-read it when the panel
  // gains focus so a change there shows up here without a reload.
  useEffect(() => {
    const onFocus = () => setScene(loadScene());
    window.addEventListener('focus', onFocus);
    return () => window.removeEventListener('focus', onFocus);
  }, []);

  const load = useCallback(async () => {
    try {
      const r = await fetch(`/quiz/profile?stance=${stance}`);
      if (r.status === 401) { setSignedOut(true); setProfile(null); return; }
      if (r.ok) { setProfile(await r.json()); setSignedOut(false); }
    } catch { /* API down — panel shows its empty state */ }
  }, [stance]);

  useEffect(() => { load(); }, [load]);

  return (
    <section className="plate jax-panel" aria-label={t('jax.title')}>
      <div className="jax-head">
        <div className="jax-scene">
          <JaxMark />
          <span className="jax-scene-label">
            {t('jax.scene.label')}: {sceneLabel(scene, t)}
          </span>
        </div>
        <div>
          <h2>{t('jax.title')}</h2>
          {profile && (
            <p className="settings-note">
              {profile.label} · {profile.answers} {t('jax.answers_so_far')}
              {profile.formed ? ` · ${t('jax.formed')}` : ''}
            </p>
          )}
          {profile && blendName(profile) && (
            <p className="jax-blend">
              {t('jax.blend.label')}: <strong>{blendName(profile)}</strong>
            </p>
          )}
          {furLine(appearance, appearanceOptions) && (
            <p className="settings-note">
              {t('jax.your_jax')}: {furLine(appearance, appearanceOptions)}
            </p>
          )}
          {bodyLine(appearance, appearanceOptions) && (
            <p className="settings-note">
              {bodyLine(appearance, appearanceOptions)}
            </p>
          )}
        </div>
      </div>

      <div className="stance-row" role="group" aria-label={t('jax.stance')}>
        {STANCES.map((s) => (
          <button key={s.key} type="button" aria-pressed={stance === s.key}
            onClick={() => setStance(s.key)}>
            {s.label}
          </button>
        ))}
      </div>
      <p className="settings-note" aria-live="polite">
        {t('jax.active_stance')}:{' '}
        {STANCES.find((s) => s.key === stance)?.label} (
        {t(`jax.stance.${STANCES.find((s) => s.key === stance)?.lens}`)})
      </p>

      {signedOut && <p>{t('dash.signin')}</p>}

      {profile && profile.formed && (
        <ul className="dim-list">
          {Object.entries(profile.dimensions).map(([dim, entry]) => (
            <li key={dim} className="dim-row">
              <span className="dim-name">{DIM_LABELS[dim] || dim}</span>
              <span className="dim-bar" aria-hidden="true">
                <span className="dim-fill"
                  style={{ width: `${Math.round((entry.score ?? 0) * 100)}%` }} />
              </span>
              <span className="dim-value">
                {entry.score === null ? '—' : `${Math.round(entry.score * 100)}%`}
                {' · '}{entry.confidence_label}
              </span>
            </li>
          ))}
        </ul>
      )}

      {profile && !profile.formed && (
        <>
          <p>{t('jax.not_formed')}</p>
          <QuizRunner stance={stance} onProgress={load} />
        </>
      )}
    </section>
  );
}
