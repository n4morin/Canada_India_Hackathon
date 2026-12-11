import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";
import { num, pct, shownTier, TIERS, troponins } from "@/lib/risk";
import DoesntFit from "./DoesntFit";
import { Count, useSize } from "./motion";
import Note from "./Note";
import { Part, Screen } from "./Stepper";

const H = 320, TOP = 34, BOTTOM = 34, LEFT = 8;

// Troponin over time. Before the retest, dashed lines show what each result would mean.
function Chart({ points, limit, futures, due, risk, tier }) {
  const [ref, { w }] = useSize();
  const side = w < 560 ? 130 : 240;
  const right = Math.max(LEFT + 120, w - side);
  const xMax = Math.max(due, ...points.map((p) => p.hours)), yMax = Math.max(limit * 1.6, ...points.map((p) => p.value), ...futures.map((f) => f.value)) * 1.08;
  const x = (h) => LEFT + 20 + (h / xMax) * (right - LEFT - 20), y = (v) => H - BOTTOM - (v / yMax) * (H - TOP - BOTTOM);
  const last = points.at(-1);
  const path = points.map((p, i) => `${i ? "L" : "M"} ${x(p.hours)} ${y(p.value)}`).join(" ");
  return (
    <div ref={ref} className="relative" style={{ height: H }}>
      {w > 0 && (
        <>
          <svg width={w} height={H} className="absolute inset-0 overflow-visible" role="img" aria-label={`Troponin: ${points.map((p) => `${num(p.value)} at ${num(p.hours)} hours`).join(", ")}. Limit ${num(limit)}.`}>
            <line x1={LEFT} x2={right} y1={H - BOTTOM} y2={H - BOTTOM} stroke="white" strokeOpacity={0.12} />
            <line x1={LEFT} x2={right} y1={y(limit)} y2={y(limit)} stroke="white" strokeOpacity={0.3} strokeDasharray="3 5" />
            <text x={(LEFT + right) / 2} y={y(limit) - 7} textAnchor="middle" className="fill-muted-foreground text-xs">Normal below {num(limit)}</text>
            {futures.map((f) => <motion.line key={f.name} x1={x(last.hours)} y1={y(last.value)} stroke="white" strokeOpacity={0.45} strokeWidth={2} strokeDasharray="5 6" initial={{ x2: x(last.hours), y2: y(last.value) }} animate={{ x2: x(due), y2: y(f.value) }} transition={{ duration: 0.3, ease: "easeOut" }} />)}
            <motion.path key={path} d={path} fill="none" stroke="white" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.4, ease: "easeOut" }} />
            {points.map((p) => (
              <g key={p.hours + "-" + p.value}>
                <circle cx={x(p.hours)} cy={y(p.value)} r={6} fill="white" stroke="var(--background)" strokeWidth={3} />
                <text x={x(p.hours)} y={y(p.value) - 15} textAnchor={p.hours === xMax ? "end" : "start"} className="fill-foreground text-base font-medium">{num(p.value)}</text>
                <text x={x(p.hours)} y={H - 10} textAnchor={p.hours === xMax ? "end" : "start"} className="fill-muted-foreground text-xs">{p.hours ? `${num(p.hours)} hours` : "First sample"}</text>
              </g>
            ))}
            {futures.length > 0 && <text x={x(due)} y={H - 10} textAnchor="end" className="fill-muted-foreground text-xs">{num(due)} hours</text>}
          </svg>
          {futures.map((f) => (
            <motion.div key={f.name} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.2, duration: 0.15 }} className="absolute -translate-y-1/2" style={{ left: right + 18, width: side - 18, top: y(f.value) }}>
              <p className="text-3xl font-semibold tracking-tight">{pct(f.risk)}</p>
              <p className="text-sm leading-snug">{f.name}</p>
              <p className="text-sm leading-snug text-muted-foreground">{f.means}</p>
            </motion.div>
          ))}
          {!futures.length && last && (
            <div className="absolute -translate-y-1/2" style={{ left: right + 18, width: side - 18, top: Math.max(60, y(last.value)) }}>
              <p className="text-5xl font-semibold tracking-tight"><Count value={risk} format={pct} /></p>
              <p className="text-sm leading-snug">risk of a heart attack</p>
              <p className={`text-sm leading-snug ${TIERS[tier].text}`}>{TIERS[tier].label}</p>
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default function Retest({ c, broken, run, busy, goTo, send }) {
  const trop = troponins(c.record), first = trop[0], last = trop.at(-1);
  const back = trop.length > 1;
  const planned = c.watches.find((w) => w.check === "troponin_repeated" && w.due_hours);
  const due = back ? last.hours : Math.max((first?.hours ?? 0) + 1, planned ? planned.hours + planned.due_hours : (first?.hours ?? 0) + 3);
  const [value, setValue] = useState("");
  const [hours, setHours] = useState(String(first ? due : 0));
  const [futures, setFutures] = useState([]);

  // What the risk would become, worked out by the same model for results that haven't happened yet.
  useEffect(() => {
    if (back || !first) return setFutures([]);
    let live = true;
    const flat = Math.round(first.value), high = Math.round(Math.max(first.value * 2, c.troponin.limit * 2));
    const ask = (v) => api("/predict", { ...c.record, labs: [...c.record.labs, { test: "troponin", value: v, hours: due }] });
    Promise.all([ask(flat), ask(high)]).then(([a, b]) => live && setFutures([
      { name: first.value > c.troponin.limit ? `If it stays around ${flat}` : "If it stays normal", means: first.value > c.troponin.limit ? "Likely a long-standing cause" : "A heart attack is less likely", value: flat, risk: a.probability },
      { name: first.value > c.troponin.limit ? "If it doubles" : `If it rises to ${high}`, means: "New heart injury", value: high, risk: b.probability },
    ])).catch(() => {});
    return () => { live = false; };
  }, [c.id, back, first?.value, due]); // eslint-disable-line

  const add = () => run(async () => { await api(`/cases/${c.id}/results`, { hours: Number(hours), labs: [{ test: "troponin", value: Number(value) }] }); setValue(""); });
  const change = back && first.value > 0 ? Math.round((last.value / first.value - 1) * 100) : 0;
  const title = !first ? "Take the first troponin" : !back ? `Repeat the troponin at ${num(due)} hours`
    : Math.abs(change) < 1 ? "The troponin hasn't changed" : `The troponin went ${change > 0 ? "up" : "down"} ${Math.abs(change)}%`;

  return (
    <Screen title={title} lead={!first ? "Without one, we can't tell if the heart is injured." : !back ? "The result can send this two ways." : c.injury_or_attack.summary}
      hint={broken.length ? "Your note needs an answer first." : !back ? "We'll bring you back when the result arrives." : null}
      action={back ? "Next: decide" : "Decide without it"} quiet={!back} onAction={() => goTo("decide")} disabled={broken.length > 0}>
      {first && <Chart points={c.troponin.points} limit={c.troponin.limit} futures={futures} due={due} risk={c.risk.probability} tier={shownTier(c.risk.tier, true)} />}

      {!back && (
        <Part title="When the result comes in">
          <p className="max-w-xl text-muted-foreground">Drop the lab report anywhere on this page. It finds the right patient by name. Or type it in:</p>
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-36 space-y-1.5"><Label htmlFor="trop">Troponin (ng/L)</Label><Input id="trop" type="number" value={value} onChange={(e) => setValue(e.target.value)} onKeyDown={(e) => e.key === "Enter" && value !== "" && add()} /></div>
            <div className="w-28 space-y-1.5"><Label htmlFor="trop-h">At hour</Label><Input id="trop-h" type="number" value={hours} onChange={(e) => setHours(e.target.value)} /></div>
            <Button disabled={busy || value === "" || hours === ""} onClick={add}>Add</Button>
            {c.label === "Mr. Shah" && first && <button className="pb-2.5 text-sm underline underline-offset-4 sm:ml-auto" disabled={busy} onClick={() => send("/inbox/example/result")}>Send Mr. Shah's lab report</button>}
          </div>
        </Part>
      )}

      {back && c.doctor_notes.length > 0 && <Part title={broken.length ? null : "Your assessment"}><Note key={c.id} c={c} broken={broken} run={run} busy={busy} /></Part>}
      {back && <DoesntFit key={c.id + "fit"} fit={c.fit} />}
    </Screen>
  );
}
