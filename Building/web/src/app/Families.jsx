import { cn } from "cn";
import { Activity, Droplets, HeartPulse, History, RotateCcw, Stethoscope, TestTube2 } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { num, pct, shownTier, TierBadge, troponins } from "@/lib/risk";
import { Count, Strand, useSize } from "./motion";
import { ecgFindings } from "./Record";

const ICONS = { troponin: TestTube2, ecg: Activity, symptoms: Stethoscope, history: History, bloods: Droplets, vitals: HeartPulse };
const COLOR = { clear: "#3ddc97", observe: "#f5b942", act: "#ff5c6c" }; // same as index.css; animated, so it needs real values
const SAY = { troponin: "the troponin", ecg: "the ECG", symptoms: "the symptoms", history: "the medical history", bloods: "the other blood tests", vitals: "the vital signs" };
const list = (w) => (w.length < 2 ? w.join("") : `${w.slice(0, -1).join(", ")} and ${w.at(-1)}`);

// What each group holds for this patient, in a few words.
function inside(key, r) {
  const bp = (t) => r.vitals.filter((v) => v.type === t).sort((a, b) => a.hours - b.hours).at(-1)?.value;
  return {
    troponin: troponins(r).map((t) => num(t.value)).join(", then "),
    ecg: r.ecg ? ecgFindings(r.ecg).join(", ") || "Nothing abnormal" : "",
    symptoms: r.admission_reasons.join(", "),
    history: r.comorbidities.join(", "),
    bloods: [["creatinine", "Creatinine"], ["glucose", "glucose"], ["haemoglobin", "haemoglobin"]].map(([k, n]) => { const l = r.labs.find((x) => x.test === k); return l && `${n} ${num(l.value)}`; }).filter(Boolean).join(", "),
    vitals: [bp("hr") && `Heart rate ${num(bp("hr"))}`, bp("sbp") && `blood pressure ${num(bp("sbp"))}/${num(bp("dbp") ?? 0)}`].filter(Boolean).join(", "),
  }[key];
}

function Ring({ value, real, tier, caption, size, delay }) {
  const r = size / 2 - 10, changed = value !== real;
  const [shown, setShown] = useState(0); // fills up as the lines arrive
  useEffect(() => { const t = setTimeout(() => setShown(value), shown === 0 ? delay : 0); return () => clearTimeout(t); }, [value]); // eslint-disable-line
  const arc = { cx: size / 2, cy: size / 2, r, fill: "none", strokeWidth: 9, pathLength: 1, strokeDasharray: "1 1" };
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg viewBox={`0 0 ${size} ${size}`} className="absolute inset-0 -rotate-90 overflow-visible" aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={9} stroke="white" strokeOpacity={0.08} />
        <motion.circle {...arc} stroke={COLOR[tier]} initial={false} animate={{ strokeDashoffset: 1 - real, strokeOpacity: changed ? 0.28 : 0 }} transition={{ duration: 0.2 }} />
        <motion.circle {...arc} strokeLinecap="round" initial={false} animate={{ strokeDashoffset: 1 - Math.max(shown, 0.004), stroke: changed ? "#ededee" : COLOR[tier] }} transition={{ duration: 0.6, ease: [0.4, 0, 0.2, 1] }} />
      </svg>
      <div className="relative flex flex-col items-center gap-1 text-center" style={{ maxWidth: size * 0.68 }}>
        <span data-testid="risk" className="leading-none font-semibold tracking-tighter" style={{ fontSize: size * 0.25 }}><Count value={shown} format={pct} duration={0.6} /></span>
        <span className="text-sm text-muted-foreground">{caption}</span>
        {!changed && <TierBadge tier={tier} className="mt-1" />}
      </div>
    </div>
  );
}

const ROW = 74, GAP = 8;

// What the risk rests on. Switch any group off to see the risk if we'd never had it; click one to see inside it.
export default function Families({ c, explanation }) {
  const { groups, without } = explanation.groups;
  const [off, setOff] = useState([]); // switched off
  const [open, setOpen] = useState([]); // showing what's inside
  const [take, setTake] = useState(0); // counts replays
  const [ref, { w }] = useSize();
  const real = c.risk.probability;
  const value = off.length ? without[[...off].sort().join(",")] ?? real : real;
  const tier = shownTier(c.risk.tier, troponins(c.record).length > 0);
  const most = Math.max(...groups.flatMap((g) => g.factors.map((f) => Math.abs(f.points))), 0.1);
  const flip = (set, key) => set((old) => (old.includes(key) ? old.filter((k) => k !== key) : [...old, key]));
  const has = groups.filter((g) => inside(g.key, c.record)); // what we know about this patient
  const on = has.filter((g) => !off.includes(g.key)), gone = has.filter((g) => off.includes(g.key)), chosen = groups.filter((g) => open.includes(g.key));
  const say = (gs) => list(gs.map((g) => SAY[g.key]));
  const caption = !gone.length ? "risk of a heart attack" : !on.length ? "from age and sex alone" : gone.length <= 2 ? `without ${say(gone)}` : on.length <= 2 ? `with just ${say(on)}` : `without ${gone.length} of these`;
  const moved = Math.round((real - value) * 100);
  const worth = (key) => Math.round((real - without[key]) * 100); // points this group adds on its own

  const n = groups.length, wide = w >= 640, H = n * ROW;
  const left = Math.min(420, w * 0.42), size = wide ? Math.min(290, w * 0.31) : 240;
  const cx = w - size / 2 - Math.min(50, w * 0.03), r = size / 2 - 5;
  const mid = (i) => (i + 0.5) * ROW;
  const meet = (i) => { const a = (i / (n - 1) - 0.5) * 1.25; return [cx - r * Math.cos(a), H / 2 + r * Math.sin(a)]; }; // fanned over the ring's left side
  const ring = <Ring key={take} value={value} real={real} tier={tier} size={size} delay={wide ? 350 : 0} caption={caption} />;

  const card = (g, i, style) => {
    const Icon = ICONS[g.key], text = inside(g.key, c.record), counted = text && !off.includes(g.key), shown = open.includes(g.key), points = worth(g.key);
    return (
      <motion.div key={g.key + take} style={style} initial={{ opacity: 0, x: -10 }} animate={{ opacity: !text ? 0.4 : counted ? 1 : 0.55, x: 0 }} transition={{ duration: 0.18, delay: i * 0.04 }}
        className={cn("flex min-w-0 items-center rounded-3xl border transition-colors", shown ? "border-white/40 bg-white/10" : "border-white/[0.09] bg-white/[0.03] hover:bg-white/[0.07]")}>
        <button type="button" aria-expanded={shown} disabled={!text} onClick={() => flip(setOpen, g.key)} className="flex h-full min-w-0 flex-1 items-center gap-3.5 pl-4 text-left">
          <span className="grid size-10 shrink-0 place-items-center rounded-full bg-white/10"><Icon className="size-4" /></span>
          <span className="min-w-0 flex-1"><span className="block font-medium">{g.name}</span><span className="block truncate text-sm text-muted-foreground">{text || "Nothing yet"}</span></span>
          {text && points !== 0 && <span className={cn("shrink-0 tabular-nums", Math.abs(points) >= 10 ? "font-semibold" : "text-sm text-muted-foreground", !counted && "line-through")}>{points > 0 ? "+" : "−"}{Math.abs(points)}</span>}
        </button>
        {text && <Switch aria-label={`Count ${SAY[g.key]}`} checked={counted} onCheckedChange={() => flip(setOff, g.key)} className="mx-4" />}
      </motion.div>
    );
  };

  return (
    <section className="space-y-6" data-testid="families">
      <div className="flex min-h-10 items-center justify-between gap-4">
        <p className="text-muted-foreground" aria-live="polite">
          {!gone.length ? "Thicker lines matter more. Switch any off to see the risk without it."
            : moved === 0 ? "That makes almost no difference." : <>{moved > 0 ? "Without that, the risk drops" : "Without that, the risk goes up"} <b className="font-semibold text-foreground">from {pct(real)} to {pct(value)}</b>.</>}
        </p>
        {gone.length ? <Button variant="ghost" size="sm" onClick={() => setOff([])}>Turn all on</Button> : <Button variant="ghost" size="sm" onClick={() => setTake(take + 1)}><RotateCcw />Replay</Button>}
      </div>

      <div ref={ref}>
        {wide && (
          <div className="relative" style={{ height: H }}>
            <svg key={take} width={w} height={H} className="absolute inset-0 overflow-visible" aria-hidden="true">
              {groups.map((g, i) => <Strand key={g.key} id={`strand-${g.key}`} from={[left, mid(i)]} to={meet(i)} weight={1.2 + Math.min(4.8, Math.abs(real - without[g.key]) * 13)} on={!off.includes(g.key) && !!inside(g.key, c.record)} delay={off.length ? 0 : i * 0.05} />)}
            </svg>
            {groups.map((g, i) => card(g, i, { position: "absolute", left: 0, top: i * ROW + GAP / 2, width: left, height: ROW - GAP }))}
            <div className="absolute" style={{ left: cx - size / 2, top: H / 2 - size / 2 }}>{ring}</div>
          </div>
        )}
        {!wide && w > 0 && <div className="space-y-6"><div className="flex justify-center">{ring}</div><div className="grid grid-cols-1 gap-2">{groups.map((g, i) => card(g, i, { minHeight: 66 }))}</div></div>}
      </div>

      {chosen.some((g) => g.factors.length > 0) && (
        <div className="grid gap-x-12 gap-y-8 border-t pt-6 sm:grid-cols-2">
          {chosen.filter((g) => g.factors.length > 0).map((g) => (
            <motion.div key={g.key} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.15 }} className="space-y-2.5">
              <p className="font-medium">{g.name}</p>
              {g.factors.map((f) => (
                <div key={f.label} className="grid grid-cols-[minmax(0,1fr)_7rem_3.5rem] items-center gap-3 text-sm">
                  <span>{f.label}</span>
                  <span className="h-2 rounded-full bg-white/[0.07]"><motion.span className={cn("block h-full rounded-full", f.points > 0 ? "bg-foreground" : "bg-white/35")} initial={{ width: 0 }} animate={{ width: `${(Math.abs(f.points) / most) * 100}%` }} transition={{ duration: 0.25 }} /></span>
                  <span className="text-muted-foreground">{f.points > 0 ? "Raises" : "Lowers"}</span>
                </div>
              ))}
            </motion.div>
          ))}
        </div>
      )}
    </section>
  );
}
