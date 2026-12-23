// Applies accessibility settings to the document: palette tokens become
// CSS variables on :root, and behavior settings become data attributes
// the CSS keys off. This is the ONLY place colors are written to the DOM —
// components consume var(--token), never raw values.
import { palettes } from './palettes';

const kebab = (key) => key.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);

export function applyTheme(settings) {
  const root = document.documentElement;
  const palette = palettes[settings.palette] || palettes.standard;
  for (const [key, value] of Object.entries(palette)) {
    root.style.setProperty(`--${kebab(key)}`, value);
  }
  root.dataset.palette = settings.palette;
  root.dataset.highContrast = settings.high_contrast ? 'true' : 'false';
  root.dataset.safeMotion = settings.safe_motion ? 'true' : 'false';
  root.dataset.scrollbarEnabled = settings.scrollbar_enabled ? 'true' : 'false';
  root.style.setProperty('--scrollbar-width', `${settings.scrollbar_width}px`);
  root.style.setProperty('--text-scale', String(settings.text_scale));
  root.style.fontSize = `${settings.text_scale * 100}%`;
}
