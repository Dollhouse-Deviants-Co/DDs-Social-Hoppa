import { useEffect, useState } from 'react';
import { t } from '../i18n';

// Jax fur appearance settings (Batch 2 follow-on). Fur base, pattern,
// markings and eye color are a detailed USER CHOICE grounded in real
// rabbit coats — the options (slugs + plain labels) are served by
// GET /persona/appearance so the backend list is the one list. Plain
// text selects, no color swatches: meaning never rides on a swatch,
// and nothing here hard-codes a fur color into the themed UI. The
// choice is never inferred from anything; it lives in SETTINGS next
// to the identity picker. Eyes start as a matched pair; turning off
// "same color in both eyes" opens a select per eye — heterochromia,
// two different colored eyes, happens in nature and nobody is left
// out (Sonja, Dec 23, 2026). Below the fur sits Body & devices:
// ears, mobility aids, limb difference, fixed arm position, vision
// presentation, per-side hearing devices, and opt-in Down syndrome
// features — representation choices in the base build, not
// afterthoughts, served from the same endpoint.
const FIELDS = ['fur_base', 'fur_pattern', 'markings'];

// Body & devices (Add runs 2–3): ears, mobility aid, limb difference,
// fixed arm position, vision presentation, hearing devices — each
// side its own choice, like the eyes — plus the corrective items
// (dental, glasses), a prosthetic per limb, and a communication aid.
// These are first-class representation choices, never afterthoughts:
// the user is picking an avatar to represent themselves
// (Sonja, Dec 23, 2026).
const BODY_FIELDS = [
  'ears', 'mobility_aid', 'limb_difference', 'arm_position',
  'vision_presentation', 'hearing_left', 'hearing_right',
  'dental', 'corrective_eyewear',
  'prosthetic_arm_left', 'prosthetic_arm_right',
  'prosthetic_leg_left', 'prosthetic_leg_right',
  'communication_aid',
];

// Amputation levels (Add run 4): one level per limb, grouped arm
// left/right then leg left/right, in their own sub-block below — the
// level is specific (partial hand is not below the elbow), and per
// the showcase rule Jax shows it as it is, never hidden.
const AMPUTATION_FIELDS = [
  'amputation_arm_left', 'amputation_arm_right',
  'amputation_leg_left', 'amputation_leg_right',
];

// Weakness & stroke (Add run 5): the hemiparesis side and the facial
// portrayal are plain selects; the limp arms are checkboxes, one per
// side — a totally relaxed arm, distinct from the fixed-position
// arm above. The facial choice is the user's call alone, so it sits
// under its own plain note: the default is not shown.
const LIMP_FIELDS = ['arm_limp_left', 'arm_limp_right'];

export function AppearancePicker() {
  const [appearance, setAppearance] = useState(null);
  const [options, setOptions] = useState(null);
  const [sameEyes, setSameEyes] = useState(true);
  const [signedOut, setSignedOut] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetch('/persona/appearance')
      .then((r) => {
        if (r.status === 401) { if (!cancelled) setSignedOut(true); return null; }
        return r.ok ? r.json() : null;
      })
      .then((data) => {
        if (!cancelled && data) {
          setAppearance(data.appearance);
          setOptions(data.options);
          setSameEyes(!data.appearance.heterochromia);
        }
      })
      .catch(() => { /* API down — picker stays unset */ });
    return () => { cancelled = true; };
  }, []);

  const save = async (field, value) => {
    setError(null); setSaved(false);
    try {
      const r = await fetch('/persona/appearance', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ [field]: value }),
      });
      if (!r.ok) {
        const body = await r.json().catch(() => ({}));
        throw new Error(body.error || 'save');
      }
      const data = await r.json();
      setAppearance(data.appearance);
      setSaved(true);
    } catch (e) {
      setError(e.message === 'save' ? t('street.error') : e.message);
    }
  };

  // Turning "same color" back on re-matches the pair to the left
  // eye's color; turning it off just opens the two selects — each
  // side then saves on its own and the other eye keeps its color.
  const toggleSameEyes = (checked) => {
    setSameEyes(checked);
    if (checked && appearance?.heterochromia) {
      save('eye_color', appearance.eye_color_left);
    }
  };

  // valueField reads the shown value; saveField is what a change
  // writes — the matched-pair select reads the left eye (both agree)
  // but writes eye_color, which sets both eyes at once.
  const eyeSelect = (valueField, saveField, labelKey) => (
    <label key={saveField + labelKey} className="setting">
      <span>{t(labelKey)}</span>
      <select value={appearance[valueField]}
        onChange={(e) => save(saveField, e.target.value)}>
        {options.eye_color.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    </label>
  );

  if (signedOut) {
    return (
      <div className="settings-subsection">
        <h3>{t('settings.appearance.title')}</h3>
        <p>{t('settings.appearance.signin')}</p>
      </div>
    );
  }

  return (
    <div className="settings-subsection">
      <h3>{t('settings.appearance.title')}</h3>
      <p className="settings-note">{t('settings.appearance.note')}</p>
      {appearance && options && FIELDS.map((field) => (
        <label key={field} className="setting">
          <span>{t(`settings.appearance.${field}`)}</span>
          <select value={appearance[field]}
            onChange={(e) => save(field, e.target.value)}>
            {options[field].map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
        </label>
      ))}
      {appearance && options && (
        <label className="setting">
          <span>{t('settings.appearance.eyes_same')}</span>
          <input type="checkbox" checked={sameEyes}
            onChange={(e) => toggleSameEyes(e.target.checked)} />
        </label>
      )}
      {appearance && options && (sameEyes
        ? eyeSelect('eye_color_left', 'eye_color',
          'settings.appearance.eye_color')
        : [
          eyeSelect('eye_color_left', 'eye_color_left',
            'settings.appearance.eye_color_left'),
          eyeSelect('eye_color_right', 'eye_color_right',
            'settings.appearance.eye_color_right'),
        ])}
      {appearance && options && (
        <>
          <h4>{t('settings.appearance.body_title')}</h4>
          <p className="settings-note">{t('settings.appearance.body_note')}</p>
          {BODY_FIELDS.map((field) => {
            const help = options[field]
              .find((o) => o.value === appearance[field])?.help;
            return (
              <div key={field}>
                <label className="setting">
                  <span>{t(`settings.appearance.${field}`)}</span>
                  <select value={appearance[field]}
                    onChange={(e) => save(field, e.target.value)}>
                    {options[field].map((o) => (
                      <option key={o.value} value={o.value}>{o.label}</option>
                    ))}
                  </select>
                </label>
                {help && <p className="settings-note">{help}</p>}
              </div>
            );
          })}
          <h5>{t('settings.appearance.amputation_title')}</h5>
          <p className="settings-note">
            {t('settings.appearance.amputation_note')}
          </p>
          {AMPUTATION_FIELDS.map((field) => (
            <label key={field} className="setting">
              <span>{t(`settings.appearance.${field}`)}</span>
              <select value={appearance[field]}
                onChange={(e) => save(field, e.target.value)}>
                {options[field].map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </label>
          ))}
          <h5>{t('settings.appearance.weakness_title')}</h5>
          <p className="settings-note">
            {t('settings.appearance.weakness_note')}
          </p>
          <label className="setting">
            <span>{t('settings.appearance.hemiparesis')}</span>
            <select value={appearance.hemiparesis}
              onChange={(e) => save('hemiparesis', e.target.value)}>
              {options.hemiparesis.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </label>
          {LIMP_FIELDS.map((field) => (
            <label key={field} className="setting">
              <span>{t(`settings.appearance.${field}`)}</span>
              <input type="checkbox" checked={appearance[field]}
                onChange={(e) => save(field, e.target.checked)} />
            </label>
          ))}
          <label className="setting">
            <span>{t('settings.appearance.facial_droop')}</span>
            <select value={appearance.facial_droop}
              onChange={(e) => save('facial_droop', e.target.value)}>
              {options.facial_droop.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </label>
          <p className="settings-note">
            {t('settings.appearance.facial_note')}
          </p>
          <label className="setting">
            <span>{t('settings.appearance.down_syndrome_features')}</span>
            <input type="checkbox" checked={appearance.down_syndrome_features}
              onChange={(e) => save('down_syndrome_features', e.target.checked)} />
          </label>
          <label className="setting">
            <span>{t('settings.appearance.assistance_dog')}</span>
            <input type="checkbox" checked={appearance.assistance_dog}
              onChange={(e) => save('assistance_dog', e.target.checked)} />
          </label>
          <h5>{t('settings.appearance.extra_devices')}</h5>
          <p className="settings-note">
            {t('settings.appearance.extra_devices_note')}
          </p>
          {options.extra_devices.map((o) => (
            <label key={o.value} className="setting">
              <span>{o.label}</span>
              <input type="checkbox"
                checked={appearance.extra_devices.includes(o.value)}
                onChange={(e) => {
                  const next = e.target.checked
                    ? [...appearance.extra_devices, o.value]
                    : appearance.extra_devices.filter((v) => v !== o.value);
                  save('extra_devices', next);
                }} />
            </label>
          ))}
        </>
      )}
      {saved && <p className="settings-note">{t('settings.appearance.saved')}</p>}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
