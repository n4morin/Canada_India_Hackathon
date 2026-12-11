import { animate, motion, useReducedMotion } from "motion/react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";

// A number that rolls to its new value.
export function Count({ value, format, duration = 0.25 }) {
  const el = useRef(null);
  const at = useRef(value);
  const still = useReducedMotion();
  useEffect(() => {
    const run = animate(at.current, value, {
      duration: still ? 0 : duration, ease: [0.2, 0.7, 0.2, 1],
      onUpdate: (v) => { at.current = v; if (el.current) el.current.textContent = format(v); },
    });
    return () => run.stop();
  }, [value]); // eslint-disable-line
  return <span ref={el} className="tabular-nums">{format(at.current)}</span>;
}

export function useSize() {
  const ref = useRef(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  useLayoutEffect(() => {
    const watch = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }));
    watch.observe(ref.current);
    return () => watch.disconnect();
  }, []);
  return [ref, size];
}

// Fade up into place.
export const rise = (i = 0) => ({
  initial: { opacity: 0, y: 18 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0, y: -10 },
  transition: { duration: 0.15, delay: i * 0.02, ease: [0.2, 0.7, 0.2, 1] },
});

// A soft line between two points. It grows out, a dot of light runs along it, and it draws back when `on` turns off.
export function Strand({ id, from, to, weight = 2, on, delay = 0, strength = 0.5 }) {
  const [x1, y1] = from, [x2, y2] = to, mid = (x2 - x1) * 0.5;
  const d = `M ${x1} ${y1} C ${x1 + mid} ${y1}, ${x2 - mid} ${y2}, ${x2} ${y2}`;
  return (
    <g fill="none">
      <defs><linearGradient id={id} gradientUnits="userSpaceOnUse" x1={x1} x2={x2} y1="0" y2="0"><stop offset="0" stopColor="white" stopOpacity={strength * 0.25} /><stop offset="1" stopColor="white" stopOpacity={strength} /></linearGradient></defs>
      {!on && <path d={d} stroke="white" strokeOpacity={0.12} strokeWidth={1.2} strokeDasharray="1 6" strokeLinecap="round" />}
      <motion.path d={d} stroke={`url(#${id})`} strokeWidth={weight} initial={{ pathLength: 0, opacity: 0 }} animate={{ pathLength: on ? 1 : 0, opacity: on ? 1 : 0 }} transition={{ duration: 0.55, delay, ease: [0.4, 0, 0.2, 1], opacity: { duration: 0.2, delay } }} />
      {on && <motion.circle r={Math.max(2, weight * 0.55)} fill="white" style={{ offsetPath: `path("${d}")` }} initial={{ offsetDistance: "0%", opacity: 0 }} animate={{ offsetDistance: "100%", opacity: [0, 0.9, 0.9, 0] }} transition={{ duration: 0.7, delay: delay + 0.05, ease: [0.4, 0, 0.2, 1] }} />}
    </g>
  );
}
