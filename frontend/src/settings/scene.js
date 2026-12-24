// Jax's scene — a settings stub (Batch 2 addendum). The scene slot on
// the dashboard is live; per-country scene art is a later content task,
// so only the default is selectable today and the named examples are
// shown disabled, labeled as coming later. The choice is a stored
// scene_key string (local for now, like the shell's other local state).
export const SCENE_OPTIONS = [
  { key: 'default', labelKey: 'settings.scene.default' },
  { key: 'japanese-street', name: 'Japanese street', disabled: true },
  { key: 'dutch-countryside', name: 'Dutch countryside', disabled: true },
  { key: 'indian-market-street', name: 'Indian market street', disabled: true },
];

const STORAGE_KEY = 'hoppa.scene';

export function loadScene() {
  try {
    return localStorage.getItem(STORAGE_KEY) || 'default';
  } catch {
    return 'default';
  }
}

export function saveScene(key) {
  try {
    localStorage.setItem(STORAGE_KEY, key);
  } catch { /* storage unavailable — choice lasts the session */ }
}

export function sceneLabel(key, t) {
  const opt = SCENE_OPTIONS.find((o) => o.key === key) || SCENE_OPTIONS[0];
  return opt.labelKey ? t(opt.labelKey) : opt.name;
}
