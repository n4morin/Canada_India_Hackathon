import { useState } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, XAxis, YAxis } from "recharts";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Slider } from "@/components/ui/slider";
import { Table, TableBody, TableCell, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { num, pct, troponins } from "@/lib/risk";
import Marked from "./Marked";
import Pick from "./Pick";

const STATUS = { waiting: "watching", holds: "still holds", broken: "no longer holds", overdue: "overdue", not_checkable: "cannot be checked" };
const VITALS = ["hr", "sbp", "dbp", "respiratory_rate", "temperature"];
const TESTS = ["troponin", "creatinine", "glucose", "haemoglobin", "potassium", "sodium", "urea", "wbc", ...VITALS];

function DoctorNote({ c, llm, run }) {
  const [draft, setDraft] = useState("");
  return (
    <div className="space-y-3">
      {c.doctor_notes.map((n, i) => {
        const watches = c.watches.filter((w) => w.note === i);
        return (
          <div key={i} className="space-y-2">
            <p className="text-sm font-semibold">{n.author}, at {num(n.hours)} h</p>
            <Marked text={n.text} spans={watches.map((w) => ({ ...w, title: STATUS[w.status], strong: ["broken", "overdue"].includes(w.status) }))} />
            <Table><TableBody>{watches.map((w) => (
              <TableRow key={w.id}><TableCell className="whitespace-normal">{w.quote}</TableCell>
                <TableCell>{STATUS[w.status]}{w.decision && ` (${w.decision.decision === "revise" ? "revised" : "stood by"})`}</TableCell></TableRow>
            ))}</TableBody></Table>
          </div>
        );
      })}
      <Label htmlFor="assessment">Write your assessment as usual</Label>
      <Textarea id="assessment" rows={4} value={draft} onChange={(e) => setDraft(e.target.value)} />
      <div className="flex items-center gap-3">
        <Button disabled={!llm || draft.trim().length < 5} onClick={() => run(async () => { await api(`/cases/${c.id}/doctor_notes`, { text: draft }); setDraft(""); })}>Save and watch</Button>
        <span className="text-sm text-muted-foreground">{llm ? "Stays silent unless new results contradict it." : "Needs note reading switched on."}</span>
      </div>
    </div>
  );
}

function AddResults({ c, units, run }) {
  const [d, setD] = useState({ hours: String(c.now), test: "troponin", value: "", st_segment: "", t_wave: "", q_wave: "" });
  const set = (key) => (value) => setD((old) => ({ ...old, [key]: value }));
  const submit = () => run(async () => {
    const body = { hours: Number(d.hours), labs: [], vitals: [] };
    if (d.value !== "") {
      const vital = VITALS.includes(d.test);
      body[vital ? "vitals" : "labs"].push({ [vital ? "type" : "test"]: d.test, value: Number(d.value) });
    }
    if (d.st_segment || d.t_wave || d.q_wave) body.ecg = { st_segment: d.st_segment || null, t_wave: d.t_wave || null, q_wave: d.q_wave || null };
    await api(`/cases/${c.id}/results`, body);
    setD((old) => ({ ...old, value: "", st_segment: "", t_wave: "", q_wave: "" }));
  });
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-3 gap-3">
        <div className="space-y-1"><Label htmlFor="hours">Hours since first sample</Label><Input id="hours" type="number" value={d.hours} onChange={(e) => set("hours")(e.target.value)} /></div>
        <Pick label="Measurement" value={d.test} onChange={set("test")} options={TESTS.map((t) => [t, `${t} (${units[t]})`])} />
        <div className="space-y-1"><Label htmlFor="value">Value</Label><Input id="value" type="number" value={d.value} onChange={(e) => set("value")(e.target.value)} /></div>
        <Pick label="ECG ST segment" none="No change" value={d.st_segment} onChange={set("st_segment")} options={["Normal", "Elevation", "Depression"]} />
        <Pick label="ECG T wave" none="No change" value={d.t_wave} onChange={set("t_wave")} options={["Normal", "Inverted", "Peaked", "Nonspecific abnormality"]} />
        <Pick label="ECG Q wave" none="No change" value={d.q_wave} onChange={set("q_wave")} options={["Normal", "Pathological"]} />
      </div>
      <Button onClick={submit}>Add and re-score</Button>
    </div>
  );
}

const latest = (list, key, name) => list.filter((x) => x[key] === name).sort((a, b) => a.hours - b.hours).at(-1);

function WhatIf({ record, active, onChange }) {
  const rows = [
    ["Latest troponin (ng/L)", troponins(record).at(-1)?.value, 1, 1000, (r, v) => { latest(r.labs, "test", "troponin").value = v; }],
    ["Age", record.age, 18, 110, (r, v) => { r.age = v; }],
    ["Heart rate (beats/min)", latest(record.vitals, "type", "hr")?.value, 30, 200, (r, v) => { latest(r.vitals, "type", "hr").value = v; }],
  ];
  return (
    <div className="space-y-5">
      {rows.map(([label, value, min, max, apply]) => value === undefined
        ? <p key={label}>{label}: not recorded.</p>
        : (
          <div key={label} className="space-y-2">
            <div className="flex justify-between"><span>{label}</span><b className="tabular-nums">{num(value)}</b></div>
            <Slider aria-label={label} data-testid={label} value={[value]} min={min} max={Math.max(max, value)} step={1} onValueChange={([v]) => onChange((r) => apply(r, v))} />
          </div>
        ))}
      {troponins(record).length > 1 && <p className="text-sm">With two or more samples the model also reads the change between them, so a sharp fall can raise risk, as a sharp rise does.</p>}
      <div className="flex items-center gap-3">
        <Button variant="outline" disabled={!active} onClick={() => onChange(null)}>Reset</Button>
        <span className="text-sm text-muted-foreground">Exploration only. The record is not changed.</span>
      </div>
    </div>
  );
}

function Troponin({ data }) {
  if (!data.points.length) return <p>No troponin recorded.</p>;
  return (
    <div>
      <ChartContainer config={{ value: { label: "Troponin ng/L", color: "var(--primary)" } }} className="h-72 w-full">
        <LineChart data={data.points} margin={{ top: 16, right: 24, left: 8 }}>
          <CartesianGrid vertical={false} />
          <XAxis dataKey="hours" type="number" domain={[0, (max) => Math.max(3, max)]} tickFormatter={(v) => `${v} h`} />
          <YAxis domain={[0, (max) => Math.ceil(Math.max(max, data.limit * 1.5) * 1.1)]} />
          <ChartTooltip content={<ChartTooltipContent hideLabel />} />
          <ReferenceLine y={data.limit} stroke="var(--foreground)" strokeDasharray="6 4" label={{ value: `Limit ${data.limit} ng/L`, position: "insideTopRight" }} />
          <Line dataKey="value" stroke="var(--color-value)" strokeWidth={3} dot={{ r: 6 }} isAnimationActive={false} />
        </LineChart>
      </ChartContainer>
      <p className="text-sm text-muted-foreground">Troponin by hours since the first sample, against the sex-specific limit.</p>
    </div>
  );
}

function Model({ info }) {
  const m = info.oof_train_validation.metrics;
  const rows = [
    ["Trained on", `${info.trained_on.n} encounters, ${info.trained_on.events} heart attacks`],
    ["AUROC (cross-validated)", m.auroc.toFixed(3)],
    ["Calibration", `predicted ${pct(m.mean_predicted)}, observed ${pct(m.observed_rate)}, slope ${m.calibration_slope.toFixed(2)}`],
    ["Rule-in accuracy", `${pct(info.oof_train_validation.tiers.act_ppv)} of rule-ins had a heart attack`],
  ];
  return <Table><TableBody>{rows.map(([k, v]) => <TableRow key={k}><TableCell className="font-semibold">{k}</TableCell><TableCell className="whitespace-normal">{v}</TableCell></TableRow>)}</TableBody></Table>;
}

export default function Workbench({ c, view, whatif, highlights, info, units, llm, run, runWhatif }) {
  const [tab, setTab] = useState("note");
  const tabs = [["note", "Doctor's note"], ["results", "Add results"], ["whatif", "What-if"], ["trop", "Troponin"], ["source", "Admission note"], ["model", "Model"]];
  return (
    <Card>
      <CardContent>
        <Tabs value={tab} onValueChange={setTab}>
          <TabsList className="h-auto flex-wrap">{tabs.map(([k, v]) => <TabsTrigger key={k} value={k} className="px-3 py-1.5">{v}</TabsTrigger>)}</TabsList>
          <TabsContent value="note" className="pt-3"><DoctorNote c={c} llm={llm} run={run} /></TabsContent>
          <TabsContent value="results" className="pt-3"><AddResults c={c} units={units} run={run} /></TabsContent>
          <TabsContent value="whatif" className="pt-3"><WhatIf record={view.record} active={!!whatif} onChange={runWhatif} /></TabsContent>
          <TabsContent value="trop" className="pt-3"><Troponin data={c.troponin} /></TabsContent>
          <TabsContent value="source" className="max-h-96 space-y-2 overflow-auto pt-3">
            {c.problems?.map((p) => <p key={p} className="text-sm font-semibold">{p}</p>)}
            {c.findings === null && <p className="text-sm text-muted-foreground">Reading further findings.</p>}
            {c.note ? <Marked text={c.note} spans={highlights.map((h) => ({ ...h, title: h.label }))} /> : <p>Entered by hand, no note.</p>}
          </TabsContent>
          <TabsContent value="model" className="pt-3"><Model info={info} /></TabsContent>
        </Tabs>
      </CardContent>
    </Card>
  );
}
