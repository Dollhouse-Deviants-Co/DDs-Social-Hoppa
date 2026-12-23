// Typed colorblind palettes — Accessibility Suite SOP (AGENTS.md).
//
// EVERY color in the UI flows through these tokens (CSS variables set by
// applyTheme.js). Selecting a palette re-palettes the whole UI; nothing
// in a component may hard-code a color. Each palette defines the COMPLETE
// token set — scripts/check-palettes.mjs enforces that, and enforces
// that achromatopsia is pure grayscale (Day: complete color blindness,
// light-sensitive — meaning carried by contrast/labels, never hue alone).
//
// Design notes per type:
// - deuteranomaly / deuteranopia (green confusion): signals ride on
//   blue vs amber/pink, never red-vs-green.
// - protanomaly / protanopia (red confusion/dim reds): signals ride on
//   yellow vs blue/purple; red is never a sole signal.
// - tritanomaly / tritanopia (blue-yellow confusion): signals ride on
//   pink/red vs teal; blue and yellow are never paired as opposites.
// - achromatopsia: grayscale only, maximum contrast steps.

export const TOKEN_KEYS = [
  'bg', 'surface', 'surfaceMuted', 'text', 'textHeading', 'textMuted',
  'border', 'accent', 'accentStrong', 'onAccent', 'focus', 'link',
  'success', 'warning', 'danger', 'codeBg',
  'scrollbarThumb', 'scrollbarTrack', 'shadow',
];

export const PALETTE_ORDER = [
  'standard', 'deuteranomaly', 'protanomaly', 'deuteranopia',
  'protanopia', 'tritanomaly', 'tritanopia', 'achromatopsia',
];

export const PALETTE_LABELS = {
  standard: 'Standard',
  deuteranomaly: 'Deuteranomaly (green-weak)',
  protanomaly: 'Protanomaly (red-weak)',
  deuteranopia: 'Deuteranopia (no green)',
  protanopia: 'Protanopia (no red)',
  tritanomaly: 'Tritanomaly (blue-weak)',
  tritanopia: 'Tritanopia (no blue-yellow)',
  achromatopsia: 'Achromatopsia (grayscale, high contrast)',
};

export const palettes = {
  standard: {
    bg: '#0d0a10', surface: '#17121d', surfaceMuted: '#100c14',
    text: '#e8e2ee', textHeading: '#ffffff', textMuted: '#b3a8c2',
    border: '#3a2f47', accent: '#FF1E89', accentStrong: '#e91a7c',
    onAccent: '#ffffff', focus: '#00E5FF', link: '#00c2dc',
    success: '#2ee06f', warning: '#ffb300', danger: '#ff4444',
    codeBg: '#1d1626', scrollbarThumb: '#FF1E89', scrollbarTrack: '#241a30',
    shadow: 'rgba(0, 0, 0, 0.5)',
  },
  deuteranomaly: {
    bg: '#0b0e14', surface: '#151a24', surfaceMuted: '#0f131b',
    text: '#e6e9f0', textHeading: '#ffffff', textMuted: '#a9b4c6',
    border: '#31405a', accent: '#ff9f1c', accentStrong: '#f48c06',
    onAccent: '#1a1200', focus: '#4cc9f0', link: '#4cc9f0',
    success: '#3a86ff', warning: '#ffd60a', danger: '#ef476f',
    codeBg: '#1a2233', scrollbarThumb: '#ff9f1c', scrollbarTrack: '#1d2739',
    shadow: 'rgba(0, 0, 0, 0.5)',
  },
  protanomaly: {
    bg: '#0d0d12', surface: '#17171f', surfaceMuted: '#101016',
    text: '#eae8f0', textHeading: '#ffffff', textMuted: '#b0acc2',
    border: '#3c3a55', accent: '#ffd60a', accentStrong: '#ffc300',
    onAccent: '#201a00', focus: '#00f5d4', link: '#00bbf9',
    success: '#00bbf9', warning: '#ff9f1c', danger: '#c77dff',
    codeBg: '#1e1e2a', scrollbarThumb: '#ffd60a', scrollbarTrack: '#262636',
    shadow: 'rgba(0, 0, 0, 0.5)',
  },
  deuteranopia: {
    bg: '#0a0d16', surface: '#141926', surfaceMuted: '#0e1220',
    text: '#e8ebf4', textHeading: '#ffffff', textMuted: '#abb6cc',
    border: '#2f4066', accent: '#ffb703', accentStrong: '#faa307',
    onAccent: '#1c1400', focus: '#00bbf9', link: '#00bbf9',
    success: '#00bbf9', warning: '#fee440', danger: '#f15bb5',
    codeBg: '#1a2338', scrollbarThumb: '#ffb703', scrollbarTrack: '#1e2a45',
    shadow: 'rgba(0, 0, 0, 0.55)',
  },
  protanopia: {
    bg: '#0c0c10', surface: '#16161d', surfaceMuted: '#0f0f14',
    text: '#ebebf2', textHeading: '#ffffff', textMuted: '#b2b0c4',
    border: '#3a3860', accent: '#ffea00', accentStrong: '#ffd60a',
    onAccent: '#211c00', focus: '#00f5d4', link: '#00bbf9',
    success: '#00bbf9', warning: '#f15bb5', danger: '#9b5de5',
    codeBg: '#1d1d29', scrollbarThumb: '#ffea00', scrollbarTrack: '#252536',
    shadow: 'rgba(0, 0, 0, 0.55)',
  },
  tritanomaly: {
    bg: '#100a0e', surface: '#1c1218', surfaceMuted: '#140d11',
    text: '#f0e6ec', textHeading: '#ffffff', textMuted: '#c2aab8',
    border: '#4a2f42', accent: '#ff2e88', accentStrong: '#e91a7c',
    onAccent: '#ffffff', focus: '#ff9f1c', link: '#00d4b8',
    success: '#00bfa6', warning: '#ffb300', danger: '#e53935',
    codeBg: '#261622', scrollbarThumb: '#ff2e88', scrollbarTrack: '#2e1a28',
    shadow: 'rgba(0, 0, 0, 0.5)',
  },
  tritanopia: {
    bg: '#0f090d', surface: '#1a1116', surfaceMuted: '#130c10',
    text: '#f2e8ee', textHeading: '#ffffff', textMuted: '#c4aebc',
    border: '#523040', accent: '#ff2e88', accentStrong: '#d81159',
    onAccent: '#ffffff', focus: '#ff6d00', link: '#00bfa6',
    success: '#00a676', warning: '#ffab00', danger: '#d50000',
    codeBg: '#241419', scrollbarThumb: '#ff2e88', scrollbarTrack: '#2e1a24',
    shadow: 'rgba(0, 0, 0, 0.55)',
  },
  achromatopsia: {
    bg: '#000000', surface: '#1a1a1a', surfaceMuted: '#111111',
    text: '#f5f5f5', textHeading: '#ffffff', textMuted: '#c8c8c8',
    border: '#6e6e6e', accent: '#ffffff', accentStrong: '#e0e0e0',
    onAccent: '#000000', focus: '#ffffff', link: '#e8e8e8',
    success: '#d9d9d9', warning: '#bdbdbd', danger: '#9e9e9e',
    codeBg: '#222222', scrollbarThumb: '#f0f0f0', scrollbarTrack: '#2a2a2a',
    shadow: 'rgba(0, 0, 0, 0.8)',
  },
};

export default palettes;
