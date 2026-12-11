import { X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Slider } from "@/components/ui/slider";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { num, pct, troponins } from "@/lib/risk";
import Contributions from "./Contributions";
import DecisionTree from "./DecisionTree";
import { Count } from "./motion";
import Pick from "./Pick";

const VITALS = ["hr", "sbp", "dbp", "respiratory_rate", "temperature"];
const TESTS = ["troponin", "creatinine", "glucose", "haemoglobin", "potassium", "sodium", "urea", "wbc", ...VITALS];
const latest = (list, key, name) => list.filter((x) => x[key] === name).sort((a, b) => a.hours - b.hours).at(-1);

function AddResult({ c, units, run, done }) {
  const [d, setD] = useState({ hours: String(c.now), test: "troponin", value: "", st_segment: "", t_wave: "", q_wave: "" });
  const set = (key) => (value) => setD((old) => ({ ...old, [key]: value }));
  const submit = async () => {
    const body = { hours: Number(d.hours), labs: [], vitals: [] }, vital = VITALS.includes(d.test);
    if (d.value !== "") body[vital ? "vitals" : "labs"].push({ [vital ? "type" : "test"]: d.test, value: Number(d.value) });
    if (d.st_segment || d.t_wave || d.q_wave) body.ecg = { st_segment: d.st_segment || null, t_wave: d.t_wave || null, q_wave: d.q_wave || null };
    if (await run(() => api(`/cases/${c.id}/results`, body))) done();
  };
  const empty = d.value === "" && !d.st_segment && !d.t_wave && !d.q_wave;
  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-4">
        <Pick label="Test" value={d.test} onChange={set("test")} options={TESTS.map((t) => [t, `${t} (${units[t]})`])} />
        <div className="space-y-1"><Label htmlFor="value">Value</Label><Input id="value" type="number" value={d.value} onChange={(e) => set("value")(e.target.value)} /></div>
        <Pick label="ECG: ST segment" none="No change" value={d.st_segment} onChange={set("st_segment")} options={["Normal", "Elevation", "Depression"]} />
        <Pick label="ECG: T wave" none="No change" value={d.t_wave} onChange={set("t_wave")} options={["Normal", "Inverted", "Peaked", "Nonspecific abnormality"]} />
        <Pick label="ECG: Q wave" none="No change" value={d.q_wave} onChange={set("q_wave")} options={["Normal", "Pathological"]} />
        <div className="space-y-1"><Label htmlFor="hours">Hours since first sample</Label><Input id="hours" type="number" value={d.hours} onChange={(e) => set("hours")(e.target.value)} /></div>
      </div>
      <Button disabled={empty} onClick={submit}>Add result</Button>
    </div>
  );
}

function WhatIf({ c }) {
  const [record, setRecord] = useState(c.record);
  const [risk, setRisk] = useState(c.risk.probability);
  const seq = useRef(0);
  const touched = record !== c.record;
  useEffect(() => {
    if (!touched) { setRisk(c.risk.probability); return; }
    const mine = ++seq.current;
    const t = setTimeout(() => api("/predict", record).then((out) => mine === seq.current && setRisk(out.probability)).catch(() => {}), 80);
    return () => clearTimeout(t);
  }, [record, touched, c.risk.probability]);
  const first = troponins(record)[0]?.value ?? 0, many = troponins(record).length > 1;
  const rows = [
    ["Latest troponin (ng/L)", troponins(record).at(-1)?.value, many ? Math.round(first) : 1, 1000, (r, v) => { latest(r.labs, "test", "troponin").value = v; }], // never below the first: a fall counts as a change too, which reads oddly here
    ["Age", record.age, 18, 110, (r, v) => { r.age = v; }],
    ["Heart rate (per minute)", latest(record.vitals, "type", "hr")?.value, 30, 200, (r, v) => { latest(r.vitals, "type", "hr").value = v; }],
  ].filter(([, v]) => v !== undefined);
  return (
    <div className="space-y-7">
      <p className="flex items-baseline gap-3"><span className="text-5xl font-semibold tracking-tight"><Count value={risk} format={pct} /></span>{touched && <span className="text-muted-foreground">really {pct(c.risk.probability)}</span>}</p>
      {rows.map(([label, value, min, max, apply]) => (
        <div key={label} className="space-y-3">
          <div className="flex justify-between"><span>{label}</span><span className="tabular-nums">{num(value)}</span></div>
          <Slider aria-label={label} data-testid={label} value={[value]} min={Math.min(min, value)} max={Math.max(max, value)} step={1} onValueChange={([v]) => setRecord((old) => { const r = structuredClone(old); apply(r, v); return r; })} />
        </div>
      ))}
      <Button variant="outline" disabled={!touched} onClick={() => setRecord(c.record)}>Reset</Button>
    </div>
  );
}

function About({ c, explanation, info }) {
  const m = info.oof_train_validation.metrics;
  const rows = [
    ["This patient", `Between ${pct(explanation.range.low)} and ${pct(explanation.range.high)}. We work it out 8 times, each learned from different patients, and this is the lowest and highest.`],
    ["Missing", c.risk.missing.length ? c.risk.missing.map((x) => `${x}.`).join(" ") : "Nothing important."],
    ["Learned from", `${info.trained_on.n.toLocaleString()} visits, ${info.trained_on.events} with a heart attack.`],
    ["When we say rule-in", `${pct(info.oof_train_validation.tiers.act_ppv)} turned out to be a heart attack.`],
    ["Telling people apart", `Scores ${m.auroc.toFixed(2)}, where 0.5 is guessing and 1 is perfect.`],
    ["Honest percentages", `Predicted ${pct(m.mean_predicted)} on average. Really ${pct(m.observed_rate)}.`],
  ];
  return <dl className="space-y-5">{rows.map(([k, v]) => <div key={k}><dt className="text-sm text-muted-foreground">{k}</dt><dd>{v}</dd></div>)}</dl>;
}

// Everything behind the number, for when the doctor asks.
export default function Details({ show, close, c, explanation, setup, run }) {
  return (
    <Dialog.Root open={show} onOpenChange={(v) => !v && close()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/60 data-[state=open]:animate-in data-[state=open]:fade-in-0" />
        <Dialog.Content aria-describedby={undefined} className="fixed inset-y-0 right-0 z-50 w-full max-w-2xl overflow-y-auto border-l bg-background p-6 duration-150 data-[state=open]:animate-in data-[state=open]:slide-in-from-right-8 data-[state=open]:fade-in-0 sm:p-8">
          <div className="flex items-center justify-between">
            <Dialog.Title className="text-2xl font-medium tracking-tight">Why {pct(c.risk.probability)}?</Dialog.Title>
            <Dialog.Close asChild><Button variant="ghost" size="icon" aria-label="Close"><X /></Button></Dialog.Close>
          </div>
          <Tabs defaultValue="why" className="mt-5">
            <TabsList className="max-w-full justify-start overflow-x-auto">{[["why", "Why"], ["whatif", "What if"], ["add", "Add a result"], ["about", "Can I trust it?"]].map(([k, v]) => <TabsTrigger key={k} value={k} className="px-3.5">{v}</TabsTrigger>)}</TabsList>
            <TabsContent value="why" className="space-y-10 pt-6"><Contributions explanation={explanation} /><DecisionTree view={c} /></TabsContent>
            <TabsContent value="whatif" className="pt-6"><WhatIf key={c.id + c.risk_history.length} c={c} /></TabsContent>
            <TabsContent value="add" className="pt-6"><AddResult c={c} units={setup.options.units} run={run} done={close} /></TabsContent>
            <TabsContent value="about" className="pt-6"><About c={c} explanation={explanation} info={setup.info} /></TabsContent>
          </Tabs>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
