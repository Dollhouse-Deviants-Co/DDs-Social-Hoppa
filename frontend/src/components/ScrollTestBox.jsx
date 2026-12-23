import { useCallback, useEffect, useRef, useState } from 'react';
import { useSettings } from '../settings/SettingsContext';

// Actual-size scrollbar test area (Minimal menu re-entries SOP: settings
// are triable IN PLACE at actual size and actual behavior). The box
// scrolls real content; its custom vertical + horizontal bars are drawn
// at the user's chosen width, thumbs drag at the chosen settings, and
// the content keeps a reserved gutter so a bar NEVER covers text
// (No-cover SOP). When scrollbars are turned off in settings, the box
// falls back to the native scrollbar so the user sees that too.
export default function ScrollTestBox() {
  const { settings } = useSettings();
  const viewRef = useRef(null);
  const [metrics, setMetrics] = useState({ v: null, h: null });

  const measure = useCallback(() => {
    const el = viewRef.current;
    if (!el) return;
    const vMax = el.scrollHeight - el.clientHeight;
    const hMax = el.scrollWidth - el.clientWidth;
    setMetrics({
      v: vMax > 0 ? {
        size: Math.max(28, (el.clientHeight / el.scrollHeight) * el.clientHeight),
        pos: (el.scrollTop / vMax) * (el.clientHeight - Math.max(28, (el.clientHeight / el.scrollHeight) * el.clientHeight)),
        max: vMax,
      } : null,
      h: hMax > 0 ? {
        size: Math.max(28, (el.clientWidth / el.scrollWidth) * el.clientWidth),
        pos: (el.scrollLeft / hMax) * (el.clientWidth - Math.max(28, (el.clientWidth / el.scrollWidth) * el.clientWidth)),
        max: hMax,
      } : null,
    });
  }, []);

  useEffect(() => {
    measure();
    window.addEventListener('resize', measure);
    return () => window.removeEventListener('resize', measure);
  }, [measure, settings.scrollbar_width, settings.scrollbar_enabled]);

  const drag = (axis) => (e) => {
    const el = viewRef.current;
    if (!el || !metrics[axis]) return;
    e.preventDefault();
    const startCoord = axis === 'v' ? e.clientY : e.clientX;
    const startScroll = axis === 'v' ? el.scrollTop : el.scrollLeft;
    const track = axis === 'v' ? el.clientHeight : el.clientWidth;
    const thumb = metrics[axis].size;
    const max = metrics[axis].max;
    const move = (ev) => {
      const delta = (axis === 'v' ? ev.clientY : ev.clientX) - startCoord;
      const next = startScroll + (delta / Math.max(1, track - thumb)) * max;
      if (axis === 'v') el.scrollTop = next; else el.scrollLeft = next;
    };
    const up = () => {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
  };

  const w = settings.scrollbar_enabled ? settings.scrollbar_width : 0;
  const lines = Array.from({ length: 30 }, (_, i) => (
    <p key={i} className="scroll-test-line">
      Line {i + 1} — the bar sits in its own gutter; this text stays fully
      readable at every width, and the END of this line is never covered. END {i + 1}
    </p>
  ));

  return (
    <div
      className="scroll-test"
      style={{ '--test-bar-width': `${w}px` }}
      data-enabled={settings.scrollbar_enabled ? 'true' : 'false'}
    >
      <div
        className="scroll-test-view"
        ref={viewRef}
        onScroll={measure}
        style={settings.scrollbar_enabled
          ? { paddingRight: w, paddingBottom: w }
          : undefined}
      >
        <div className="scroll-test-content">{lines}</div>
      </div>
      {settings.scrollbar_enabled && metrics.v && (
        <div className="scroll-test-track-v" style={{ width: w }}>
          <div
            className="scroll-test-thumb"
            role="scrollbar"
            aria-orientation="vertical"
            aria-label="Test scrollbar (vertical)"
            onPointerDown={drag('v')}
            style={{ height: metrics.v.size, transform: `translateY(${metrics.v.pos}px)` }}
          />
        </div>
      )}
      {settings.scrollbar_enabled && metrics.h && (
        <div className="scroll-test-track-h" style={{ height: w }}>
          <div
            className="scroll-test-thumb"
            role="scrollbar"
            aria-orientation="horizontal"
            aria-label="Test scrollbar (horizontal)"
            onPointerDown={drag('h')}
            style={{ width: metrics.h.size, transform: `translateX(${metrics.h.pos}px)` }}
          />
        </div>
      )}
    </div>
  );
}
