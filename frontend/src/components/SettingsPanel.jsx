import { PALETTE_LABELS, PALETTE_ORDER, palettes } from '../theme/palettes';
import { useSettings } from '../settings/SettingsContext';
import { IdentityPicker, ScenePicker } from './IdentityPicker';
import { AppearancePicker } from './AppearancePicker';
import { RepresentationRequests } from './RepresentationRequests';
import { ConnectionsPanel } from './ConnectionsPanel';
import ScrollTestBox from './ScrollTestBox';
import Tooltip from './Tooltip';

// Sensory Suite settings screen. Every control changes the live UI the
// moment it moves (SettingsContext applies + persists), and the test
// area at the bottom reflects the CURRENT settings at actual size —
// no leaving the page to try anything (Minimal menu re-entries SOP).
export default function SettingsPanel() {
  const { settings, updateSettings } = useSettings();
  const set = (key) => (e) => {
    const v = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    updateSettings({ [key]: e.target.type === 'number' || e.target.dataset.numeric ? Number(v) : v });
  };

  return (
    <section className="settings-panel" aria-label="Accessibility settings">
      <h2>Accessibility — Dollhouse Deviants™ Sensory Suite</h2>
      <p className="settings-note">
        Focus Mode and Safe Motion exist because some brains can’t take
        that much stimulation while listening, watching, or learning —
        these are ordinary settings, here from the start.
      </p>

      <div className="settings-grid">
        <label className="setting">
          <span>Color palette (typed colorblind support)</span>
          <select value={settings.palette} onChange={set('palette')}>
            {PALETTE_ORDER.map((key) => (
              <option key={key} value={key}>{PALETTE_LABELS[key]}</option>
            ))}
          </select>
        </label>

        <label className="setting setting-check">
          <input type="checkbox" checked={settings.high_contrast}
            onChange={set('high_contrast')} />
          <span>High contrast</span>
        </label>

        <label className="setting setting-check">
          <input type="checkbox" checked={settings.tooltips_enabled}
            onChange={set('tooltips_enabled')} />
          <span>Tooltips</span>
        </label>

        <label className="setting">
          <span>Tooltip delay — {settings.tooltip_delay_ms} ms</span>
          <input type="range" min="0" max="2000" step="50" data-numeric="1"
            value={settings.tooltip_delay_ms} onChange={set('tooltip_delay_ms')} />
        </label>

        <label className="setting setting-check">
          <input type="checkbox" checked={settings.scrollbar_enabled}
            onChange={set('scrollbar_enabled')} />
          <span>Large scrollbars</span>
        </label>

        <label className="setting">
          <span>Scrollbar width — {settings.scrollbar_width} px</span>
          <input type="range" min="24" max="64" step="1" data-numeric="1"
            disabled={!settings.scrollbar_enabled}
            value={settings.scrollbar_width} onChange={set('scrollbar_width')} />
        </label>

        <label className="setting setting-check">
          <input type="checkbox" checked={settings.safe_motion}
            onChange={set('safe_motion')} />
          <span>Safe Motion (reduce animation)</span>
        </label>

        <label className="setting">
          <span>Text size — {Math.round(settings.text_scale * 100)}%</span>
          <input type="range" min="0.75" max="2" step="0.05" data-numeric="1"
            value={settings.text_scale} onChange={set('text_scale')} />
        </label>
      </div>

      <ConnectionsPanel />
      <IdentityPicker />
      <AppearancePicker />
      <RepresentationRequests />
      <ScenePicker />

      <div className="settings-test-area">
        <h3>Try it here — live, at actual size</h3>
        <div className="swatches" aria-label="Current palette swatches">
          {Object.entries(palettes[settings.palette]).slice(0, 10).map(([k, v]) => (
            <span key={k} className="swatch" title={k}
              style={{ background: v }}>
              <span className="swatch-label">{k}</span>
            </span>
          ))}
        </div>
        <p>
          Sample text in the current palette.{' '}
          <span className="glow-pink">Pinstripe glow</span> stays crisp at
          every size, and meaning never rides on color alone — every
          swatch above is labeled.
        </p>
        <p>
          <Tooltip label="Tooltips pop at your chosen delay, on hover and on keyboard focus. Escape closes them.">
            <button type="button">Hover or tab here to test the tooltip</button>
          </Tooltip>
        </p>
        <ScrollTestBox />
        <p className="settings-readout">
          Scrollbar readout: {settings.scrollbar_enabled
            ? `${settings.scrollbar_width}px wide, drag the thumbs`
            : 'off — native scrollbar shown'} · Tooltip delay:{' '}
          {settings.tooltips_enabled ? `${settings.tooltip_delay_ms} ms` : 'off'} ·
          Palette: {PALETTE_LABELS[settings.palette]}
        </p>
      </div>
    </section>
  );
}
