import { useCallback, useEffect, useState } from 'react';
import { t } from '../i18n';
import JaxPanel from './JaxPanel';
import Tooltip from './Tooltip';

// Dashboard (Batch 2 shell, Batch 3 data). Plate order is the user's
// per-device choice: the layout is stored server-side per account
// under a device key kept on this device (VISION-FIRSTRUN.md §1), and
// plates render in that order, minus the hidden ones. The Feed plate
// is the unified inbox — the user's own posts plus the mentions and
// replies aimed at them, across every connected app — and Waiting On
// You is the same stream narrowed to what needs an answer. Before
// anything connects, both plates say so honestly; demo data is
// labelled demo wherever it shows.

const DEVICE_KEY_STORAGE = 'hoppa.device-key';
const KNOWN_PLATES = ['feed', 'heat', 'waiting', 'compose', 'posts', 'calendar', 'jax'];

function deviceKey() {
  try {
    let key = localStorage.getItem(DEVICE_KEY_STORAGE);
    if (!key) {
      key = 'device-' + Math.random().toString(36).slice(2, 10);
      localStorage.setItem(DEVICE_KEY_STORAGE, key);
    }
    return key;
  } catch {
    return 'device-web';
  }
}

function useInbox(query) {
  const [data, setData] = useState(null);
  const [signedOut, setSignedOut] = useState(false);
  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const r = await fetch('/inbox' + (query ? '?' + query : ''));
        if (!live) return;
        if (r.status === 401) { setSignedOut(true); return; }
        if (r.ok) setData(await r.json());
      } catch { /* API down — empty state stands */ }
    })();
    return () => { live = false; };
  }, [query]);
  return { data, signedOut };
}

function InboxList({ items }) {
  return (
    <ul className="heat-items">
      {items.map((item) => (
        <li key={item.platform + ':' + item.platform_item_id}>
          <strong>
            {item.kind === 'own_post'
              ? t('inbox.you')
              : (item.author_display_name || item.author_handle || '')}
          </strong>
          {' · '}{item.platform}{' · '}
          {item.occurred_at ? new Date(item.occurred_at).toLocaleString() : ''}
          {item.demo ? ' · ' + t('inbox.demo') : ''}
          <br />{item.body}
        </li>
      ))}
    </ul>
  );
}

function FeedPlate() {
  const { data, signedOut } = useInbox('');
  return (
    <section className="plate plate-wide" aria-label={t('dash.feed.title')}>
      <h2>{t('dash.feed.title')}</h2>
      {signedOut && <p>{t('dash.signin')}</p>}
      {data && data.items.length > 0 ? (
        <InboxList items={data.items} />
      ) : (
        <>
          <p>{t('dash.feed.placeholder')}</p>
          <p className="lane-chip">{t('street.trending')}</p>
        </>
      )}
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
                      <li key={item.label}>
                        {item.label}
                        {typeof item.count === 'number' ? ' · ' + item.count : ''}
                        {item.rare_voice ? ' · ' + t('dash.heat.rare_voice') : ''}
                      </li>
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
  const { data, signedOut } = useInbox('kind=mention,reply');
  return (
    <section className="plate" aria-label={t('dash.waiting.title')}>
      <h2>{t('dash.waiting.title')}</h2>
      {signedOut && <p>{t('dash.signin')}</p>}
      {data && data.items.length > 0 ? (
        <InboxList items={data.items} />
      ) : (
        <p>{t('dash.waiting.placeholder')}</p>
      )}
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

const PLATES = {
  feed: FeedPlate,
  heat: HeatPlate,
  waiting: WaitingPlate,
  compose: ComposePlate,
  posts: PostsPlate,
  calendar: CalendarPlate,
  jax: JaxPanel,
};

export default function Dashboard() {
  const [layout, setLayout] = useState({ order: KNOWN_PLATES, hidden: [] });

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const r = await fetch('/layout/' + encodeURIComponent(deviceKey()));
        if (live && r.ok) {
          const body = await r.json();
          if (body.layout && Array.isArray(body.layout.order)) setLayout(body.layout);
        }
      } catch { /* default order stands */ }
    })();
    return () => { live = false; };
  }, []);

  const visible = layout.order.filter(
    (id) => PLATES[id] && !layout.hidden.includes(id));
  return (
    <div className="dash-grid">
      {visible.map((id) => {
        const Plate = PLATES[id];
        return <Plate key={id} />;
      })}
    </div>
  );
}
