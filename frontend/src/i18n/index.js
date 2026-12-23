// i18n: language is data, not code. Locale strings live in JSON data files
// next to this module; adding a language is adding a data file, never a code
// change. RTL locales (ar/he/ur) carry "dir": "rtl" and App mirrors layout.
import en from './en.json';

const locales = { en };

export function loadLocale(code) {
  return locales[code] || en;
}

export function t(key, code = 'en') {
  const strings = loadLocale(code).strings;
  return strings[key] || en.strings[key] || key;
}
