// Accessibility settings — frontend mirror of backend/app/accessibility.py.
// Keys match the API 1:1. Defaults are the SOP defaults: tooltips ON at
// ~500ms, large scrollbars ON at 50px, standard palette.
export const SETTINGS_DEFAULTS = {
  palette: 'standard',
  tooltips_enabled: true,
  tooltip_delay_ms: 500,
  scrollbar_enabled: true,
  scrollbar_width: 50,
  safe_motion: false,
  text_scale: 1.0,
  high_contrast: false,
};

const STORAGE_KEY = 'hoppa.accessibility';

export function loadLocalSettings() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { ...SETTINGS_DEFAULTS };
    return { ...SETTINGS_DEFAULTS, ...JSON.parse(raw) };
  } catch {
    return { ...SETTINGS_DEFAULTS };
  }
}

export function saveLocalSettings(settings) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
  } catch {
    /* storage unavailable — settings still apply for this session */
  }
}
