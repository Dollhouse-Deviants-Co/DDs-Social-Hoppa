// Palette integrity check (Batch 1.75) — run: npm run check:palettes
//
// Fails (exit 1) unless:
//  1. all 8 palettes exist and define the COMPLETE, identical token set;
//  2. every token value parses as a color;
//  3. the achromatopsia palette is pure grayscale (R == G == B in every
//     value) — complete color blindness support is a data guarantee,
//     not a hope.
import { palettes, PALETTE_ORDER, TOKEN_KEYS } from '../src/theme/palettes.js';

let failures = 0;
const fail = (msg) => { failures += 1; console.error(`FAIL: ${msg}`); };

function parseColor(value) {
  const hex = /^#([0-9a-f]{6})$/i.exec(value.trim());
  if (hex) {
    const n = parseInt(hex[1], 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  const rgba = /^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i.exec(value.trim());
  if (rgba) return [Number(rgba[1]), Number(rgba[2]), Number(rgba[3])];
  return null;
}

const expected = [...TOKEN_KEYS].sort().join(',');
for (const name of PALETTE_ORDER) {
  const palette = palettes[name];
  if (!palette) { fail(`palette "${name}" is missing`); continue; }
  const keys = Object.keys(palette).sort().join(',');
  if (keys !== expected) {
    fail(`palette "${name}" token set differs.\n  expected: ${expected}\n  actual:   ${keys}`);
  }
  for (const [key, value] of Object.entries(palette)) {
    if (!parseColor(value)) fail(`palette "${name}" token "${key}" is not a parseable color: ${value}`);
  }
}

const achro = palettes.achromatopsia;
if (achro) {
  for (const [key, value] of Object.entries(achro)) {
    const rgb = parseColor(value);
    if (rgb && !(rgb[0] === rgb[1] && rgb[1] === rgb[2])) {
      fail(`achromatopsia token "${key}" is not grayscale: ${value} (rgb ${rgb})`);
    }
  }
}

if (failures) {
  console.error(`\n${failures} palette check(s) failed.`);
  process.exit(1);
}
console.log(`Palettes OK: ${PALETTE_ORDER.length} palettes × ${TOKEN_KEYS.length} tokens; achromatopsia is pure grayscale.`);
