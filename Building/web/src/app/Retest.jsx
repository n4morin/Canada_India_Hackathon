import { cn } from "cn";
import { Check, TriangleAlert } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";
import { num, pct, shownTier, TIERS, troponins } from "@/lib/risk";
import Causes from "./Causes";
import { Count, Strand, useSize } from "./motion";
import { NoteCard, useNote } from "./Note";
import { Part, Screen } from "./Stepper";

const CHANGED = 0.2; // a 20% change is what the medical definition counts as a new injury

function Box({ state, title, means, risk, tier, style, delay }) {
  return (
    <motion.div style={style} initial={{ opacity: 0, x: -8 }} animate={{ opacity: state === "not" ? 0.35 : 1, x: 0 }} transition={{ duration: 0.18, delay }} data-state={state}
      className={cn("flex items-center gap-5 rounded-3xl border px-5 py-4", state === "yes" ? "border-white/50 bg-white/10" : "border-white/[0.09] bg-white/[0.03]")}>
      <div className="min-w-0 flex-1">
        <p className="flex items-center gap-2 text-lg font-medium">{state === "yes" && <span className="grid size-6 shrink-0 place-items-center rounded-full bg-primary text-primary-foreground"><Check className="size-3.5" /></span>}{title}</p>
        <p className="mt-0.5 text-sm leading-snug text-muted-foreground">{means}</p>
      </div>
      {risk !== undefined && <div className="text-right"><p className={cn("text-4xl font-semibold tracking-tight", state !== "not" && TIERS[tier].text)}><Count value={risk} format={pct} /></p><p className="text-xs text-muted-foreground">risk</p></div>}
    </motion.div>
  );
}

// The first test, and the two ways the second can go. Thicker lines lead to higher risk.
function Fork({ first, ways }) {
  const [ref, { w }] = useSize();
  const wide = w >= 640, H = 300, boxH = 112;
  const startW = Math.min(240, w * 0.27), endX = w * 0.45;
  const y = [H * 0.24, H * 0.76];
  return (
    <div ref={ref}>
      {wide && (
        <div className="relative" style={{ height: H }}>
          <svg width={w} height={H} className="absolute inset-0 overflow-visible" aria-hidden="true">
            {ways.map((o, i) => <Strand key={i} id={`way-${i}`} from={[startW, H / 2]} to={[endX, y[i]]} weight={1.5 + (o.risk ?? 0.2) * 5} strength={o.state === "yes" ? 0.8 : 0.45} on={o.state !== "not"} delay={i * 0.08} />)}
          </svg>
          <div className="absolute flex flex-col justify-center rounded-3xl border border-white/[0.09] bg-white/[0.03] px-5" style={{ left: 0, top: H / 2 - 66, width: startW, height: 132 }}>{first}</div>
          {ways.map((o, i) => <Box key={i} {...o} delay={0.12 + i * 0.06} style={{ position: "absolute", left: endX, right: 0, top: y[i] - boxH / 2, height: boxH }} />)}
        </div>
      )}
      {!wide && w > 0 && <div className="space-y-3"><div className="rounded-3xl border border-white/[0.09] bg-white/[0.03] p-5">{first}</div>{ways.map((o, i) => <Box key={i} {...o} />)}</div>}
    </div>
  );
}

export default function Retest({ c, broken, run, busy, goTo, send, setup }) {
  const trop = troponins(c.record), first = trop[0], last = trop.at(-1), limit = c.troponin.limit;
  const back = trop.length > 1, high = first && first.value > limit;
  const planned = c.watches.find((w) => w.check === "troponin_repeated" && w.due_hours);
  const due = first ? Math.max(first.hours + 1, planned ? planned.hours + planned.due_hours : first.hours + 3) : 0;
  const [value, setValue] = useState("");
  const [hours, setHours] = useState(String(due));
  const [guess, setGuess] = useState(null); // what the risk would become, from the same model
  const her = c.record.sex === "F";

  useEffect(() => {
    if (!first) return;
    let live = true;
    const others = c.record.labs.filter((l) => l.test !== "troponin" || l === first);
    const ask = (v) => api("/predict", { ...c.record, labs: [...others, { test: "troponin", value: Math.round(v), hours: due }] });
    Promise.all([ask(Math.max(first.value * 2, limit * 2)), ask(first.value)]).then(([a, b]) => live && setGuess([a, b])).catch(() => {});
    return () => { live = false; };
  }, [c.id, first?.value, due]); // eslint-disable-line

  const add = () => run(async () => { await api(`/cases/${c.id}/results`, { hours: Number(hours), labs: [{ test: "troponin", value: Number(value) }] }); setValue(""); });

  const change = back && first.value > 0 ? last.value / first.value - 1 : 0;
  const moved = back && (high ? Math.abs(change) >= CHANGED : last.value > limit);
  const percent = Math.abs(Math.round(change * 100));
  const tier = shownTier(c.risk.tier, true);
  const ckd = c.record.comorbidities.includes("Chronic kidney disease");
  const ways = first ? [
    { state: !back ? "maybe" : moved ? "yes" : "not", title: !back ? (high ? "If it goes up" : "If it goes high") : moved ? (percent ? `It went ${change > 0 ? "up" : "down"} ${percent}%` : "It went high") : "If it had gone up", means: moved ? `From ${num(first.value)} to ${num(last.value)}. The injury is happening now.` : "The injury is happening now. Likely a heart attack.", risk: moved ? c.risk.probability : guess?.[0].probability, tier: moved ? tier : guess?.[0].tier ?? "observe" },
    { state: !back ? "maybe" : moved ? "not" : "yes", title: !back ? (high ? "If it stays the same" : "If it stays normal") : moved ? "If it had stayed the same" : high ? "It stayed about the same" : "It stayed normal", means: high ? `An older injury${ckd ? ", like from weak kidneys" : ""}. Less likely a heart attack.` : "The heart isn't injured. Less likely a heart attack.", risk: back && !moved ? c.risk.probability : guess?.[1].probability, tier: back && !moved ? tier : guess?.[1].tier ?? "observe" },
  ] : [];

  // A new result makes the old note out of date, so Cohere writes it again.
  const saved = c.doctor_notes.at(-1);
  const stale = back && !!saved && (broken.length > 0 || saved.hours < last.hours);
  const note = useNote(c, { ai: setup.options.llm_key, wanted: stale });
  const settle = (decision) => Promise.all(broken.map((w) => api(`/cases/${c.id}/watches/${w.id}/decision`, { decision })));
  const accept = async () => { if (await run(async () => { await settle("revise"); await api(`/cases/${c.id}/doctor_notes`, { text: note.text }); })) goTo("decide"); };
  const keepOld = async () => { if (await run(() => settle("stand_by"))) goTo("decide"); };
  const open = stale || (back && note.editing);

  const title = !first ? "Take the first troponin" : !back ? "Repeat the troponin" : !moved ? (high ? "The troponin hasn't changed" : "The troponin is still normal") : percent ? `The troponin went ${change > 0 ? "up" : "down"} ${percent}%` : "The troponin is now high";
  const lead = !first ? "It's a blood test that shows if the heart is injured."
    : !back ? (high ? `One high result shows ${her ? "her" : "his"} heart is injured. A second, at ${num(due)} hours, shows if it's happening now.` : `The first one is normal, but troponin can take hours to rise. A second, at ${num(due)} hours, makes sure.`)
      : c.injury_or_attack.summary;

  return (
    <Screen title={title} lead={lead} hint={note.writing ? "Cohere is updating the note." : open ? "Check the new note below." : null}
      extra={stale && <Button size="lg" variant="ghost" disabled={busy} onClick={keepOld}>Keep the old note</Button>}
      action={!back ? "Decide without it" : open ? "Looks right" : "Next: decide"} quiet={!back} onAction={open ? accept : () => goTo("decide")} disabled={busy || (open && !note.ready)}>
      {first && <Fork ways={ways} first={<><p className="text-sm text-muted-foreground">First test</p><p className="text-4xl font-semibold tracking-tight">{num(first.value)}</p><p className="text-sm text-muted-foreground">Normal is below {num(limit)}</p></>} />}

      {!back && (
        <Part title={first ? "Got the second result?" : "Got the result?"}>
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-40 space-y-1.5"><Label htmlFor="trop">Troponin (ng/L)</Label><Input id="trop" type="number" value={value} onChange={(e) => setValue(e.target.value)} onKeyDown={(e) => e.key === "Enter" && value !== "" && add()} /></div>
            <div className="w-40 space-y-1.5"><Label htmlFor="trop-h">Hours after the first</Label><Input id="trop-h" type="number" value={hours} onChange={(e) => setHours(e.target.value)} /></div>
            <Button disabled={busy || value === "" || hours === ""} onClick={add}>Add</Button>
            {c.label === "Mr. Shah" && first && <Button variant="outline" disabled={busy} onClick={() => send("/inbox/example/result")}>Send Mr. Shah's lab report</Button>}
          </div>
          <p className="text-sm text-muted-foreground">Or drop the lab report anywhere on this page.</p>
        </Part>
      )}


      {back && <Causes fit={c.fit} />}
      {back && saved && (
        <Part title={stale ? "The new note" : "The note"}>
          <NoteCard c={c} note={note} saved={stale ? null : saved}>
            {broken.length > 0 && <p className="mb-6 flex gap-3 rounded-2xl bg-act-soft p-4"><TriangleAlert className="mt-0.5 size-5 shrink-0 text-act" /><span>The old note said "{broken[0].quote.replace(/[.]$/, "")}". That no longer holds.</span></p>}
          </NoteCard>
        </Part>
      )}
    </Screen>
  );
}
