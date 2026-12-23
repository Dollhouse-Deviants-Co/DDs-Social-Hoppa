import { useEffect, useId, useRef, useState } from 'react';
import { useSettings } from '../settings/SettingsContext';

// Fast custom tooltip (AGENTS.md SOP): pops at the user's configured
// delay (~500ms default — NOT the slow native title delay), on hover AND
// keyboard focus, hides on leave/blur, Escape dismisses. Suppressed
// entirely when the user turns tooltips off in settings.
export default function Tooltip({ label, children }) {
  const { settings } = useSettings();
  const [visible, setVisible] = useState(false);
  const timer = useRef(null);
  const id = useId();

  const show = () => {
    if (!settings.tooltips_enabled) return;
    timer.current = setTimeout(() => setVisible(true), settings.tooltip_delay_ms);
  };
  const hide = () => {
    clearTimeout(timer.current);
    setVisible(false);
  };

  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => {
    if (!settings.tooltips_enabled) setVisible(false);
  }, [settings.tooltips_enabled]);

  useEffect(() => {
    if (!visible) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') hide(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [visible]);

  return (
    <span
      className="tooltip-wrap"
      onMouseEnter={show}
      onMouseLeave={hide}
      onFocus={show}
      onBlur={hide}
    >
      <span aria-describedby={visible ? id : undefined}>{children}</span>
      {visible && (
        <span role="tooltip" id={id} className="tooltip-bubble">
          {label}
        </span>
      )}
    </span>
  );
}
