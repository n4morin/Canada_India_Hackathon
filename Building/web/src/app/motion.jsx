import { animate, useReducedMotion } from "motion/react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";

// A number that rolls to its new value.
export function Count({ value, format }) {
  const el = useRef(null);
  const at = useRef(value);
  const still = useReducedMotion();
  useEffect(() => {
    const run = animate(at.current, value, {
      duration: still ? 0 : 0.25, ease: [0.2, 0.7, 0.2, 1],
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
