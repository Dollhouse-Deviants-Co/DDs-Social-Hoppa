import { useCallback, useEffect, useState } from 'react';
import { t } from '../i18n';

// Representation requests (Add run 3, Sonja Dec 23, 2026): a real
// place to ask. Some devices are one-offs nobody can research in
// advance — if a device or a representation isn't in the appearance
// lists, the user asks here. The request is stored server-side,
// listed back to its owner with an honest status word, and
// reviewable. Copy rule, enforced in the strings: no fake promises —
// a request is read and considered; its status says where it stands.
export function RepresentationRequests() {
  const [requests, setRequests] = useState(null);
  const [categories, setCategories] = useState([]);
  const [category, setCategory] = useState('assistive_device');
  const [title, setTitle] = useState('');
  const [details, setDetails] = useState('');
  const [signedOut, setSignedOut] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const r = await fetch('/representation-requests');
      if (r.status === 401) { setSignedOut(true); return; }
      if (!r.ok) return;
      const data = await r.json();
      setRequests(data.requests || []);
      setCategories(data.categories || []);
    } catch { /* API down — panel shows its empty state */ }
  }, []);

  useEffect(() => { load(); }, [load]);

  const submit = async (e) => {
    e.preventDefault();
    setError(null); setSent(false); setBusy(true);
    try {
      const r = await fetch('/representation-requests', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ category, title, details }),
      });
      if (!r.ok) {
        const body = await r.json().catch(() => ({}));
        throw new Error(body.error || 'save');
      }
      setTitle(''); setDetails('');
      setSent(true);
      await load();
    } catch (err) {
      setError(err.message === 'save' ? t('street.error') : err.message);
    } finally { setBusy(false); }
  };

  if (signedOut) {
    return (
      <div className="settings-subsection">
        <h3>{t('settings.requests.title')}</h3>
        <p>{t('settings.requests.signin')}</p>
      </div>
    );
  }

  return (
    <div className="settings-subsection">
      <h3>{t('settings.requests.title')}</h3>
      <p className="settings-note">{t('settings.requests.note')}</p>
      <form onSubmit={submit}>
        <label className="setting">
          <span>{t('settings.requests.category')}</span>
          <select value={category}
            onChange={(e) => setCategory(e.target.value)}>
            {categories.map((c) => (
              <option key={c.value} value={c.value}>{c.label}</option>
            ))}
          </select>
        </label>
        <label className="setting">
          <span>{t('settings.requests.field_title')}</span>
          <input type="text" value={title} maxLength={120} required
            onChange={(e) => setTitle(e.target.value)} />
        </label>
        <label className="setting">
          <span>{t('settings.requests.field_details')}</span>
          <textarea value={details} maxLength={2000} rows={4}
            onChange={(e) => setDetails(e.target.value)} />
        </label>
        <button type="submit" className="plate-button" disabled={busy}>
          {t('settings.requests.submit')}
        </button>
      </form>
      {sent && <p className="settings-note">{t('settings.requests.sent')}</p>}
      {error && <p role="alert">{error}</p>}
      <h4>{t('settings.requests.yours')}</h4>
      {requests && requests.length === 0 && (
        <p className="settings-note">{t('settings.requests.empty')}</p>
      )}
      {requests && requests.length > 0 && (
        <ul className="request-list">
          {requests.map((r) => (
            <li key={r.id} className="request-row">
              <strong>{r.title}</strong>
              {' · '}{r.category_label}
              {' · '}<span className="request-status">{r.status_label}</span>
              {r.details && (
                <p className="settings-note">{r.details}</p>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
