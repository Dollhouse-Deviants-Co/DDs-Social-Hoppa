import { loadLocale, t } from './i18n';

// Batch 0 SHELL ONLY. The product dashboard (Jax, heat map, composer) is
// Batch 2+. This shell exists to prove the frontend builds and to carry the
// i18n structure (language as data, RTL-ready) from the first commit.
export default function App() {
  const locale = loadLocale('en');
  return (
    <main dir={locale.dir} style={{ fontFamily: 'system-ui, sans-serif', padding: '2rem' }}>
      <h1>{t('app.name')}™</h1>
      <p>{t('app.tagline')}</p>
      <p>{t('shell.batch')}</p>
      <footer>{t('app.byline')}</footer>
    </main>
  );
}
