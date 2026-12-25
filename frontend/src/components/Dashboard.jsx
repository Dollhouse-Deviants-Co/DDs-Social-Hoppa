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

// Compose (Batch 4): a real multi-app composer wired to the composer
// API. Drafts live in The Lab on the user's account; the approval gate
// is visible in the plate — Send stays disabled, with the reason next
// to it, until the user approves the draft themselves. Jax's
// suggestions arrive as one Lab draft with pickable wordings; picking
// one loads its text, and nothing sends from a suggestion directly.
const PLATFORM_LIMITS = { twitter: 280, bluesky: 300, mastodon: 500, fake: 280 };

async function api(path, options) {
  const r = await fetch(path, options);
  let body = null;
  try { body = await r.json(); } catch { /* no body */ }
  return { ok: r.ok, status: r.status, body };
}

function jsonOptions(method, payload) {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  };
}

function ComposePlate() {
  const [text, setText] = useState('');
  const [selected, setSelected] = useState([]);
  const [connections, setConnections] = useState([]);
  const [drafts, setDrafts] = useState([]);
  const [currentId, setCurrentId] = useState(null);
  const [signedOut, setSignedOut] = useState(false);
  const [notice, setNotice] = useState('');
  const [sendLines, setSendLines] = useState([]);
  const [scheduleFor, setScheduleFor] = useState('');
  const [jaxMode, setJaxMode] = useState('topic');
  const [jaxTopic, setJaxTopic] = useState('');
  const [jaxReplyId, setJaxReplyId] = useState('');
  const [replyTargets, setReplyTargets] = useState([]);
  const [suggestions, setSuggestions] = useState([]);
  const [personaNote, setPersonaNote] = useState('');

  const current = drafts.find((d) => d.id === currentId) || null;
  const limit = selected.length
    ? Math.min(...selected.map((p) => PLATFORM_LIMITS[p] || 280))
    : 280;
  const overLimit = text.length > limit;

  const loadDrafts = useCallback(async () => {
    const r = await api('/composer/drafts');
    if (r.status === 401) { setSignedOut(true); return; }
    if (r.ok) setDrafts(r.body.drafts);
  }, []);

  useEffect(() => {
    (async () => {
      const c = await api('/connections');
      if (c.status === 401) { setSignedOut(true); return; }
      if (c.ok) setConnections(c.body.connections);
      const inbox = await api('/inbox?kind=mention,reply');
      if (inbox.ok) setReplyTargets(inbox.body.items);
      loadDrafts();
    })();
  }, [loadDrafts]);

  const togglePlatform = (platform) => {
    setSelected((prev) => (prev.includes(platform)
      ? prev.filter((p) => p !== platform)
      : [...prev, platform]));
  };

  const save = async () => {
    setNotice(''); setSendLines([]);
    const replyTo = current && current.reply_to
      ? current.reply_to.inbox_item_id
      : (jaxMode === 'reply' && jaxReplyId ? Number(jaxReplyId) : null);
    const payload = { body: text, platforms: selected,
                      reply_to_inbox_item_id: replyTo };
    const r = current && current.status === 'draft'
      ? await api('/composer/drafts/' + current.id, jsonOptions('PUT', payload))
      : await api('/composer/drafts', jsonOptions('POST', payload));
    if (r.ok) {
      setCurrentId(r.body.draft.id);
      setNotice(t('dash.compose.saved'));
      loadDrafts();
    } else if (r.body && r.body.error) {
      setNotice(r.body.error);
    }
  };

  const loadDraft = (d) => {
    setCurrentId(d.id);
    setText(d.body);
    setSelected(d.platforms || []);
    setSuggestions([]);
    setPersonaNote('');
    setSendLines([]);
    setNotice('');
  };

  const discard = async (d) => {
    const r = await api('/composer/drafts/' + d.id, { method: 'DELETE' });
    if (r.ok) {
      if (currentId === d.id) {
        setCurrentId(null); setText(''); setSelected([]);
      }
      loadDrafts();
    } else if (r.body && r.body.error) {
      setNotice(r.body.error);
    }
  };

  const act = async (action) => {
    if (!current) return;
    setSendLines([]);
    const payload = action === 'schedule'
      ? jsonOptions('POST', { scheduled_for: new Date(scheduleFor).toISOString() })
      : { method: 'POST' };
    const r = await api('/composer/drafts/' + current.id + '/' + action, payload);
    if (r.ok) {
      if (action === 'send' && r.body.send) {
        const send = r.body.send;
        setNotice(send.ok
          ? t('dash.compose.sent_ok')
          : (send.partial ? t('dash.compose.sent_partial')
                          : t('dash.compose.sent_failed')));
        setSendLines(send.results.map((res) =>
          res.platform + ': ' + (res.ok
            ? 'sent' + (res.demo ? ' (' + t('dash.compose.sent_demo') + ')' : '')
            : res.error)));
      } else if (action === 'approve') {
        setNotice(t('dash.compose.approved_note'));
      }
      loadDrafts();
    } else if (r.body && r.body.error) {
      setNotice(r.body.error);
    }
  };

  const askJax = async () => {
    setNotice(''); setSendLines([]);
    const context = jaxMode === 'reply'
      ? { type: 'reply', inbox_item_id: Number(jaxReplyId) }
      : jaxMode === 'topic'
        ? { type: 'topic', topic: jaxTopic }
        : { type: 'prompt', prompt: text };
    const r = await api('/composer/suggest',
      jsonOptions('POST', { context, platforms: selected }));
    if (r.ok) {
      setSuggestions(r.body.suggestions);
      setPersonaNote(r.body.persona && r.body.persona.note
        ? r.body.persona.note : '');
      setCurrentId(r.body.draft.id);
      setText(r.body.draft.body);
      setSelected(r.body.draft.platforms || []);
      loadDrafts();
    } else if (r.body && r.body.error) {
      setNotice(r.body.error);
    }
  };

  const pickSuggestion = async (s) => {
    const r = await api('/composer/suggestions/' + s.id + '/pick',
      { method: 'POST' });
    if (r.ok) {
      setText(r.body.draft.body);
      setSuggestions((prev) => prev.map((x) =>
        x.id === s.id ? { ...x, status: 'approved' } : x));
      loadDrafts();
    } else if (r.body && r.body.error) {
      setNotice(r.body.error);
    }
  };

  const sendBlockedWhy = !current ? ''
    : current.status === 'draft' ? t('dash.compose.send_blocked_draft')
    : current.status === 'scheduled' ? t('dash.compose.send_blocked_scheduled')
    : (current.status === 'sent' || current.status === 'failed')
      ? t('dash.compose.send_blocked_done') : '';

  return (
    <section className="plate" aria-label={t('dash.compose.title')}>
      <h2>{t('dash.compose.title')}</h2>
      <p className="settings-note">{t('dash.compose.prompt')}</p>
      {signedOut && <p>{t('dash.signin')}</p>}
      <textarea className="compose-box" rows={4} value={text}
        placeholder={t('dash.compose.placeholder')}
        aria-label={t('dash.compose.title')}
        onChange={(e) => setText(e.target.value)} />
      <div className="compose-actions">
        <span className={'char-count' + (overLimit ? ' over' : '')}>
          {text.length} / {limit}
        </span>
        {overLimit && <span className="settings-note">
          {t('dash.compose.over_limit')}</span>}
      </div>
      <div className="compose-platforms">
        <span>{t('dash.compose.platforms')}:</span>
        {connections.map((c) => {
          const connected = !!c.account;
          return (
            <button key={c.platform} type="button"
              className="platform-toggle"
              aria-pressed={selected.includes(c.platform)}
              disabled={!connected}
              onClick={() => togglePlatform(c.platform)}>
              {c.label}{connected ? '' : ' · ' + t('dash.compose.not_connected')}
            </button>
          );
        })}
      </div>
      <div className="compose-actions">
        <Tooltip label={t('dash.compose.note')}>
          <button type="button" className="plate-button" onClick={save}
            disabled={!text.trim() || overLimit || signedOut}>
            {t('dash.compose.save')}
          </button>
        </Tooltip>
        {notice && <span role="status">{notice}</span>}
      </div>
      {sendLines.length > 0 && (
        <ul className="heat-items">
          {sendLines.map((line) => <li key={line}>{line}</li>)}
        </ul>
      )}
      {current && (
        <div>
          <p>
            <span className="status-chip">
              {t('dash.compose.status')}: {current.status}</span>
            {current.status === 'scheduled' && current.scheduled_for && (
              <> · {t('dash.compose.scheduled_for')}{' '}
                {new Date(current.scheduled_for).toLocaleString()}</>
            )}
          </p>
          <div className="compose-controls">
            {current.status === 'draft' && (
              <button type="button" className="plate-button"
                onClick={() => act('approve')}>
                {t('dash.compose.approve')}
              </button>
            )}
            <button type="button" className="plate-button"
              onClick={() => act('send')}
              disabled={current.status !== 'approved'}>
              {t('dash.compose.send')}
            </button>
            {sendBlockedWhy && (
              <span className="settings-note">{sendBlockedWhy}</span>)}
            {current.status === 'approved' && (
              <>
                <label>
                  {t('dash.compose.schedule_prompt')}{' '}
                  <input type="datetime-local" value={scheduleFor}
                    onChange={(e) => setScheduleFor(e.target.value)} />
                </label>
                <button type="button" className="plate-button"
                  onClick={() => act('schedule')} disabled={!scheduleFor}>
                  {t('dash.compose.schedule')}
                </button>
              </>
            )}
            {current.status === 'scheduled' && (
              <button type="button" className="plate-button"
                onClick={() => act('unschedule')}>
                {t('dash.compose.unschedule')}
              </button>
            )}
          </div>
        </div>
      )}
      <h3>{t('dash.compose.jax_title')}</h3>
      <p className="settings-note">{t('dash.compose.jax_note')}</p>
      <div className="jax-controls">
        <select value={jaxMode} aria-label={t('dash.compose.jax_title')}
          onChange={(e) => setJaxMode(e.target.value)}>
          <option value="reply">{t('dash.compose.jax_mode_reply')}</option>
          <option value="topic">{t('dash.compose.jax_mode_topic')}</option>
          <option value="prompt">{t('dash.compose.jax_mode_prompt')}</option>
        </select>
        {jaxMode === 'reply' && (
          replyTargets.length > 0 ? (
            <select value={jaxReplyId}
              onChange={(e) => setJaxReplyId(e.target.value)}>
              <option value="">—</option>
              {replyTargets.map((item) => (
                <option key={item.id} value={item.id}>
                  {(item.author_display_name || item.author_handle || '') +
                    ' · ' + (item.body || '').slice(0, 60)}
                </option>
              ))}
            </select>
          ) : <span className="settings-note">
              {t('dash.compose.jax_reply_none')}</span>
        )}
        {jaxMode === 'topic' && (
          <input type="text" value={jaxTopic} maxLength={120}
            placeholder={t('dash.compose.jax_topic_placeholder')}
            onChange={(e) => setJaxTopic(e.target.value)} />
        )}
        <button type="button" className="plate-button" onClick={askJax}
          disabled={signedOut
            || (jaxMode === 'reply' && !jaxReplyId)
            || (jaxMode === 'topic' && !jaxTopic.trim())
            || (jaxMode === 'prompt' && !text.trim())}>
          {t('dash.compose.jax_ask')}
        </button>
      </div>
      {personaNote && <p className="settings-note">{personaNote}</p>}
      {suggestions.length > 0 && (
        <>
          <p className="settings-note">{t('dash.compose.jax_pick_note')}</p>
          <ul className="suggest-list">
            {suggestions.map((s) => (
              <li key={s.id} className="suggest-row">
                <span className="status-chip">
                  {t('dash.compose.variant.' + (s.rationale.variant || 'standard'))}
                </span>
                {s.rationale.note && (
                  <span className="settings-note"> · {s.rationale.note}</span>)}
                <p>{s.body}</p>
                <button type="button" className="plate-button"
                  onClick={() => pickSuggestion(s)}
                  disabled={s.status === 'approved'}>
                  {t('dash.compose.jax_pick')}
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      <h3>{t('street.drafts')}</h3>
      {drafts.length === 0 ? (
        <p className="settings-note">{t('dash.compose.lab_empty')}</p>
      ) : (
        <ul className="lab-list">
          {drafts.map((d) => (
            <li key={d.id} className="lab-row">
              <span className="status-chip">{d.status}</span>
              {' · '}{(d.platforms || []).join(', ')}
              <p>{d.body}</p>
              <div className="compose-actions">
                <button type="button" className="plate-button plate-button-quiet"
                  onClick={() => loadDraft(d)}>
                  {t('dash.compose.load')}
                </button>
                <button type="button" className="plate-button plate-button-quiet"
                  onClick={() => discard(d)}
                  disabled={d.status === 'sending' || d.status === 'sent'}>
                  {t('dash.compose.discard')}
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <p className="settings-note">{t('dash.compose.note')}</p>
    </section>
  );
}

function PostsPlate() {
  const [upcoming, setUpcoming] = useState([]);
  useEffect(() => {
    let live = true;
    (async () => {
      const r = await api('/composer/calendar');
      if (live && r.ok) {
        setUpcoming(r.body.items.filter((i) => i.status === 'scheduled'));
      }
    })();
    return () => { live = false; };
  }, []);
  return (
    <section className="plate plate-quiet" aria-label={t('dash.posts.title')}>
      <h2>{t('dash.posts.title')} · {t('street.analytics')}</h2>
      {upcoming.length > 0 ? (
        <>
          <h3>{t('dash.posts.upcoming')}</h3>
          <ul className="upcoming-list">
            {upcoming.map((item) => (
              <li key={item.draft_id + ':' + item.scheduled_for}
                className="upcoming-row">
                <strong>{(item.platforms || []).join(', ')}</strong>
                {' · '}{t('dash.posts.scheduled_on')}{' '}
                {new Date(item.scheduled_for).toLocaleString()}
                <p>{item.body}</p>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p>{t('dash.posts.placeholder')}</p>
      )}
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
