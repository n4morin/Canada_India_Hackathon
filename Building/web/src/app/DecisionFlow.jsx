import { cn } from "cn";
import { Activity, HeartPulse, History, Pause, Play, RotateCcw, Stethoscope, TestTube2, User } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { pct, shownTier, TierBadge, troponins } from "@/lib/risk";
import { Count, useSize } from "./motion";

const ICONS = { "Age and sex": User, "Medical history": History, Symptoms: Stethoscope, "Vitals and blood tests": HeartPulse, ECG: Activity, "First troponin": TestTube2, "Repeat troponin": TestTube2 };
const points = (change) => `${change >= 0 ? "+" : "−"}${(Math.abs(change) * 100).toFixed(1)}`;
const GAP = 8;
const COLOR = { clear: "#3ddc97", observe: "#f5b942", act: "#ff5c6c" }; // same as index.css; animated, so it needs real values

// Plays the facts in one at a time. A new result carries on from where it was.
function usePlayer(count) {
  const still = useReducedMotion();
  const [step, setStep] = useState(still ? count - 1 : -1);
  const [playing, setPlaying] = useState(!still);
  const before = useRef(count);
  useEffect(() => {
    if (count > before.current) { if (still) setStep(count - 1); else setPlaying(true); }
    if (count < before.current) setStep((s) => Math.min(s, count - 1));
    before.current = count;
  }, [count, still]);
  useEffect(() => {
    if (!playing) return;
    if (step >= count - 1) { setPlaying(false); return; }
    const t = setTimeout(() => setStep((s) => s + 1), step < 0 ? 40 : 130);
    return () => clearTimeout(t);
  }, [playing, step, count]);
  return { step, playing, setPlaying, jump: (i) => { setPlaying(false); setStep(i); }, replay: () => { setStep(-1); setPlaying(true); } };
}

const curve = (x1, y1, x2, y2) => `M ${x1} ${y1} C ${x1 + (x2 - x1) * 0.55} ${y1}, ${x2 - (x2 - x1) * 0.55} ${y2}, ${x2} ${y2}`;

// A line, thicker the more that fact mattered, and a dash that runs along it as the fact arrives.
function Beam({ d, lit, width = 1.5, spark, delay = 0 }) {
  return (
    <g fill="none" strokeLinecap="round">
      <path d={d} stroke="white" strokeOpacity={0.07} strokeWidth={1.2} />
      <motion.path d={d} stroke="white" strokeWidth={width} initial={false} animate={{ strokeOpacity: lit ? 0.26 : 0 }} transition={{ duration: 0.1, delay }} />
      {spark !== null && (
        <motion.path key={spark} d={d} pathLength={1} stroke="white" strokeWidth={Math.max(2.2, width)} strokeDasharray="0.16 1.4"
          initial={{ strokeDashoffset: 0.16, opacity: 1 }} animate={{ strokeDashoffset: -1, opacity: [1, 1, 0] }} transition={{ duration: 0.22, delay, ease: "easeInOut" }} />
      )}
    </g>
  );
}

function Fact({ fact, state, onClick, style }) {
  const Icon = ICONS[fact.step] || TestTube2;
  return (
    <motion.button type="button" onClick={onClick} style={style} aria-current={state === "now" ? "step" : undefined}
      initial={false} animate={{ opacity: state === "later" ? 0.35 : 1, scale: state === "now" ? 1.02 : 1 }} transition={{ duration: 0.12 }}
      className={cn("flex min-w-0 items-center gap-3 rounded-2xl border px-3.5 text-left transition-[background,border-color] duration-100 hover:bg-white/[0.07]",
        state === "now" ? "border-white/30 bg-white/[0.08]" : "border-white/[0.06] bg-white/[0.035]")}>
      <span className={cn("grid size-9 shrink-0 place-items-center rounded-full transition-colors duration-100", state === "later" ? "bg-white/5 text-muted-foreground" : "bg-white/10 text-foreground")}><Icon className="size-4" /></span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-medium">{fact.step}</span>
        {fact.detail && <span className="block truncate text-xs text-muted-foreground">{fact.detail}</span>}
      </span>
      {fact.change !== null && state !== "later" && <motion.span initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} className={cn("text-sm tabular-nums", Math.abs(fact.change) >= 0.05 ? "font-semibold text-white" : "text-muted-foreground")}>{points(fact.change)}</motion.span>}
    </motion.button>
  );
}

function Orb({ value, size, done, tier }) {
  const r = size / 2 - 9;
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="absolute -rotate-90 overflow-visible" aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} fill="transparent" stroke="white" strokeOpacity={0.08} strokeWidth={8} />
        <motion.circle cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={8} strokeLinecap="round" pathLength={1} strokeDasharray="1 1"
          initial={false} animate={{ strokeDashoffset: 1 - Math.max(value, 0.004), stroke: done ? COLOR[tier] : "#ededee" }} transition={{ duration: 0.25, ease: [0.2, 0.7, 0.2, 1] }} />
      </svg>
      <div className="relative flex flex-col items-center gap-0.5 text-center">
        <span data-testid="risk" className="font-semibold tracking-tighter" style={{ fontSize: size * 0.25, lineHeight: 1 }}><Count value={value} format={pct} /></span>
        <span className="text-xs text-muted-foreground">risk of heart attack</span>
        <motion.span className="mt-1" initial={false} animate={{ opacity: done ? 1 : 0, y: done ? 0 : 6 }} transition={{ duration: 0.15 }}><TierBadge tier={tier} /></motion.span>
      </div>
    </div>
  );
}

function Story({ fact, last, playing }) {
  const text = playing ? "Adding up the evidence." : !fact ? "Nothing known yet." : fact.change === null ? `Starting from ${fact.detail}.`
    : Math.abs(fact.change) < 0.005 ? `${fact.step} barely changes the risk.`
      : `${fact.step}${fact.detail ? ` (${fact.detail.length > 70 ? fact.detail.slice(0, 68) + "…" : fact.detail})` : ""} ${fact.change > 0 ? "raises" : "lowers"} the risk from ${pct(last.probability)} to ${pct(fact.probability)}.`;
  return (
    <div className="min-w-0 flex-1 text-muted-foreground" aria-live="polite">
      <motion.p key={text} initial={{ opacity: 0.3 }} animate={{ opacity: 1 }} transition={{ duration: 0.15 }}>{text}</motion.p>
    </div>
  );
}

export default function DecisionFlow({ view }) {
  const facts = view.build_up;
  const n = facts.length;
  const { step, playing, setPlaying, jump, replay } = usePlayer(n);
  const [ref, { w }] = useSize();
  const at = facts[Math.min(step, n - 1)];
  const done = step >= n - 1;
  const tier = shownTier(view.risk.tier, troponins(view.record).length > 0);
  const risk = at?.probability ?? 0;

  const wide = w >= 640;
  const H = Math.max(400, n * 62);
  const factW = Math.min(440, w * 0.44), orb = Math.min(290, w * 0.32);
  const cx = w - orb / 2 - Math.min(60, w * 0.04), r = orb / 2 - 5; // the ring
  const factY = (i) => (i + 0.5) * (H / n);
  // Where each line meets the ring: fanned out over its left side.
  const meet = (i) => { const a = n > 1 ? (i / (n - 1) - 0.5) * 1.3 : 0; return [cx - r * Math.cos(a), H / 2 + r * Math.sin(a)]; };
  const state = (i) => (i === step ? "now" : i < step ? "done" : "later");

  return (
    <section className="space-y-4">
      <div className="flex min-h-10 items-center justify-between gap-4">
        <Story fact={at} last={facts[step - 1]} playing={playing} />
        <div className="flex shrink-0 gap-1">
          {!done && <Button variant="ghost" size="icon" className="size-10" aria-label={playing ? "Pause" : "Play"} onClick={() => setPlaying(!playing)}>{playing ? <Pause /> : <Play />}</Button>}
          <Button variant="ghost" size="sm" onClick={replay}><RotateCcw />Replay</Button>
        </div>
      </div>
        <div ref={ref}>
          {wide && (
            <div className="relative" style={{ height: H }}>
              <svg width={w} height={H} className="absolute inset-0" aria-hidden="true">
                {facts.map((f, i) => <Beam key={i} d={curve(factW, factY(i), ...meet(i))} lit={i <= step} width={1.2 + Math.min(5, Math.abs(f.change || 0) * 18)} spark={i === step ? step : null} />)}
              </svg>
              {facts.map((f, i) => <Fact key={f.step + i} fact={f} state={state(i)} onClick={() => jump(i)} style={{ position: "absolute", left: 0, width: factW, top: factY(i) - H / n / 2 + GAP / 2, height: H / n - GAP }} />)}
              <div className="absolute" style={{ left: cx - orb / 2, top: H / 2 - orb / 2 }}><Orb value={risk} size={orb} done={done} tier={tier} /></div>
            </div>
          )}
          {!wide && w > 0 && (
            <div className="space-y-4">
              <div className="flex justify-center py-3"><Orb value={risk} size={200} done={done} tier={tier} /></div>
              <div className="grid grid-cols-1 gap-2">{facts.map((f, i) => <Fact key={f.step + i} fact={f} state={state(i)} onClick={() => jump(i)} style={{ minHeight: 56 }} />)}</div>
            </div>
          )}
        </div>
    </section>
  );
}
