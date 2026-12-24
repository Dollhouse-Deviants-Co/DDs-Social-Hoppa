import { useCallback, useEffect, useState } from 'react';
import { t } from '../i18n';
import JaxPanel from './JaxPanel';
import Tooltip from './Tooltip';

// Dashboard shell (Batch 2). Plate order per the ratified proposal:
// Feed, Heat, Waiting On You, Compose (up front), Your Posts (quiet),
// Your Day (calendar), Jax ambient. Everything here is an honest
// placeholder until accounts connect in Batch 3 — plates say so in
// their own copy; nothing invents posts, people, or numbers.

function FeedPlate() {
  return (
    <section className="plate plate-wide" aria-label={t('dash.feed.title')}>
      <h2>{t('dash.feed.title')}</h2>
      <p>{t('dash.feed.placeholder')}</p>
      <p className="lane-chip">{t('street.trending')}</p>
    </section>
  );
}

function HeatPlate() {
  const [heat, setHeat] = useState(null);
  const [topic, setTopic] = useState('');
  const [signedOut, setSignedOut] = useState(false);

  const load = useCallback(async () => {
    try {
      const r = await fetch('/heat');
      if (r.status === 401) { setSignedOut(true); return; }
      if (r.ok) setHeat(await r.json());
    } catch { /* API down — empty state stands */ }
  }, []);

  useEffect(() => { load(); }, [load]);

  const addTopic = async (e) => {
    e.preventDefault();
    const value = topic.trim();
    if (!value) return;
    const r = await fetch('/interests', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind: 'topic', value }),
    });
    if (r.ok) { setTopic(''); load(); }
  };

  return (
    <section className="plate plate-wide" aria-label={t('dash.heat.title')}>
      <h2>{t('dash.heat.title')}</h2>
      {signedOut && <p>{t('dash.signin')}</p>}
      {heat && (
        <>
          <p className="settings-note">{heat.note}</p>
          <div className="heat-lanes">
            {heat.lanes.map((lane) => (
              <div key={lane.key} className="heat-lane">
                <h3>{lane.label}</h3>
                {lane.items.length > 0 ? (
                  <ul className="heat-items">
                    {lane.items.map((item) => (
                      <li key={item.label}>{item.label}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="settings-note">{lane.empty_copy}</p>
                )}
              </div>
            ))}
          </div>
          <form className="heat-add" onSubmit={addTopic}>
            <label>
              {t('dash.heat.add_prompt')}{' '}
              <input type="text" value={topic} maxLength={255}
                onChange={(e) => setTopic(e.target.value)} />
            </label>
            <button type="submit">{t('dash.heat.add_button')}</button>
          </form>
        </>
      )}
    </section>
  );
}

function WaitingPlate() {
  return (
    <section className="plate" aria-label={t('dash.waiting.title')}>
      <h2>{t('dash.waiting.title')}</h2>
      <p>{t('dash.waiting.placeholder')}</p>
    </section>
  );
}

const LAB_KEY = 'hoppa.lab-drafts';

function ComposePlate() {
  const [draft, setDraft] = useState('');
  const [saved, setSaved] = useState(false);
  const save = () => {
    if (!draft.trim()) return;
    try {
      const existing = JSON.parse(localStorage.getItem(LAB_KEY) || '[]');
      existing.push({ body: draft, saved_at: new Date().toISOString() });
      localStorage.setItem(LAB_KEY, JSON.stringify(existing));
    } catch { /* storage unavailable — the note below still applies */ }
    setDraft('');
    setSaved(true);
  };
  return (
    <section className="plate" aria-label={t('dash.compose.title')}>
      <h2>{t('dash.compose.title')}</h2>
      <p className="settings-note">{t('dash.compose.prompt')}</p>
      <textarea className="compose-box" rows={4} value={draft}
        placeholder={t('dash.compose.placeholder')}
        aria-label={t('dash.compose.title')}
        onChange={(e) => { setDraft(e.target.value); setSaved(false); }} />
      <div className="compose-actions">
        <Tooltip label={t('dash.compose.note')}>
          <button type="button" className="plate-button" onClick={save}
            disabled={!draft.trim()}>
            {t('dash.compose.save')}
          </button>
        </Tooltip>
        {saved && <span role="status">{t('dash.compose.saved')}</span>}
      </div>
      <p className="settings-note">{t('dash.compose.note')}</p>
    </section>
  );
}

function PostsPlate() {
  return (
    <section className="plate plate-quiet" aria-label={t('dash.posts.title')}>
      <h2>{t('dash.posts.title')} · {t('street.analytics')}</h2>
      <p>{t('dash.posts.placeholder')}</p>
    </section>
  );
}

function CalendarPlate() {
  return (
    <section className="plate" aria-label={t('dash.calendar.title')}>
      <h2>{t('dash.calendar.title')}</h2>
      <p>{t('dash.calendar.placeholder')}</p>
    </section>
  );
}

export default function Dashboard() {
  return (
    <div className="dash-grid">
      <FeedPlate />
      <HeatPlate />
      <WaitingPlate />
      <ComposePlate />
      <PostsPlate />
      <CalendarPlate />
      <JaxPanel />
    </div>
  );
}
