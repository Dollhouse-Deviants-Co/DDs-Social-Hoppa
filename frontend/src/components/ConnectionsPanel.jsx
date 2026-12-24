import { useCallback, useEffect, useState } from 'react';
import { t } from '../i18n';

// Connected accounts (Batch 3). One row per surface the app knows:
// what it can honestly do (the capability ledger), whether the app
// credentials for it exist yet, and the user's own connection state.
// Connect for a real platform leaves for its OAuth flow; a platform
// whose credentials are not set up says so plainly and its button
// stays disabled — nothing pretends to connect. Sync pulls the user's
// own posts, mentions, and replies; disconnect removes the local
// tokens. Demo data is labelled demo wherever it appears.
export function ConnectionsPanel() {
  const [surfaces, setSurfaces] = useState(null);
  const [signedOut, setSignedOut] = useState(false);
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState('');

  const load = useCallback(async () => {
    try {
      const r = await fetch('/connections');
      if (r.status === 401) { setSignedOut(true); return; }
      if (r.ok) setSurfaces((await r.json()).connections);
    } catch { /* API down — the note below stands */ }
  }, []);

  useEffect(() => { load(); }, [load]);

  const act = async (surface, action) => {
    setBusy(surface.platform + ':' + action);
    setStatus('');
    try {
      if (action === 'connect' && surface.platform !== 'fake') {
        // Real platforms: the connect endpoint redirects into OAuth.
        window.location.href = '/connections/' + surface.platform + '/connect';
        return;
      }
      const url = action === 'connect'
        ? '/connections/' + surface.platform + '/connect'
        : action === 'sync'
          ? '/connections/' + surface.platform + '/sync'
          : '/connections/' + surface.platform;
      const method = action === 'sync' ? 'POST' : action === 'disconnect' ? 'DELETE' : 'GET';
      const r = await fetch(url, { method });
      const body = await r.json().catch(() => ({}));
      if (!r.ok) {
        setStatus(body.error || t('connections.failed'));
      } else if (action === 'sync') {
        const s = body.synced || {};
        setStatus(t('connections.synced')
          .replace('{posts}', s.own_posts ?? 0)
          .replace('{mentions}', s.mentions ?? 0)
          .replace('{replies}', s.replies ?? 0));
      } else {
        setStatus(action === 'connect'
          ? t('connections.connected') : t('connections.disconnected'));
      }
      if (r.ok) load();
    } catch {
      setStatus(t('connections.failed'));
    } finally {
      setBusy('');
    }
  };

  return (
    <div className="settings-connections">
      <h3>{t('connections.title')}</h3>
      <p className="settings-note">{t('connections.note')}</p>
      {signedOut && <p>{t('dash.signin')}</p>}
      {surfaces && (
        <ul className="connection-list">
          {surfaces.map((surface) => (
            <li key={surface.platform} className="connection-row">
              <div>
                <strong>{surface.label}</strong>
                <p className="settings-note">
                  {surface.account
                    ? t('connections.status_connected')
                    : surface.configured
                      ? t('connections.status_not_connected')
                      : surface.connectable
                        ? t('connections.status_unconfigured')
                        : t('connections.status_unavailable')}
                </p>
                {surface.capability_notes && (
                  <p className="settings-note">{surface.capability_notes}</p>
                )}
              </div>
              <div className="compose-actions">
                {surface.account ? (
                  <>
                    <button type="button" className="plate-button"
                      disabled={busy !== ''}
                      onClick={() => act(surface, 'sync')}>
                      {t('connections.sync')}
                    </button>
                    <button type="button" className="plate-button plate-button-quiet"
                      disabled={busy !== ''}
                      onClick={() => act(surface, 'disconnect')}>
                      {t('connections.disconnect')}
                    </button>
                  </>
                ) : (
                  <button type="button" className="plate-button"
                    disabled={!surface.configured || busy !== ''}
                    onClick={() => act(surface, 'connect')}>
                    {t('connections.connect')}
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      {status && <p role="status">{status}</p>}
    </div>
  );
}

export default ConnectionsPanel;
