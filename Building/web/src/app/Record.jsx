import { cn } from "cn";
import { TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { num } from "@/lib/risk";
import Doc from "./Doc";
import { Screen } from "./Stepper";

export const NAMES = { troponin: "Troponin", creatinine: "Creatinine", glucose: "Glucose", urea: "Urea", wbc: "White cells", haemoglobin: "Haemoglobin", potassium: "Potassium", sodium: "Sodium", hr: "Heart rate", respiratory_rate: "Breathing rate", temperature: "Temperature" };
const UNITS = { umol: "µmol", "10^9": "10⁹" };
const unit = (u) => Object.entries(UNITS).reduce((s, [a, b]) => s.replace(a, b), u || "");

export function ecgFindings(ecg) {
  if (!ecg) return [];
  const out = [];
  if (ecg.st_segment && ecg.st_segment !== "Normal") out.push(`ST ${ecg.st_segment.toLowerCase()}`);
  if (ecg.t_wave && ecg.t_wave !== "Normal") out.push(ecg.t_wave === "Inverted" ? "Inverted T waves" : `${ecg.t_wave} T waves`);
  if (ecg.q_wave === "Pathological") out.push("Pathological Q waves");
  return out;
}

// What we took from the note, grouped the way a doctor would say it. The review endpoint sends
// the same rows with every mention of each point attached; this is the fallback without them.
export function facts(record, units) {
  const f = record.flags || {}, late = (h) => (h ? ` at ${num(h)} h` : "");
  const latest = (type) => record.vitals.filter((v) => v.type === type).sort((a, b) => a.hours - b.hours).at(-1);
  const bp = latest("sbp") && latest("dbp") ? [["Blood pressure", `${num(latest("sbp").value)}/${num(latest("dbp").value)} mmHg`]] : [];
  const symptoms = [...record.admission_reasons];
  if (f.chest_text && !symptoms.includes("Chest pain")) symptoms.push("Chest pain");
  if (f.pain_radiating) symptoms.push("Pain that spreads");
  if (f.exertional) symptoms.push("Chest pain on exertion");
  if (!f.chest_text) symptoms.push("No chest pain");
  const history = [...record.comorbidities, ...[["own_cad_history", "Coronary disease"], ["dyslipidemia", "High cholesterol"], ["family_history", "Family history of heart disease"]].filter(([k]) => f[k]).map(([, v]) => v)];
  return [
    ["Symptoms", symptoms.map((x) => [x])],
    ["History", history.map((x) => [x])],
    ["ECG", record.ecg ? (ecgFindings(record.ecg).length ? ecgFindings(record.ecg) : ["Normal"]).map((x) => [x]) : [["Not done"]]],
    ["Bloods", [...record.labs].sort((a, b) => (b.test === "troponin") - (a.test === "troponin") || a.hours - b.hours).map((l) => [NAMES[l.test], `${num(l.value)} ${unit(units[l.test])}${late(l.hours)}`])],
    ["Vital signs", [...["hr", "respiratory_rate", "temperature"].map(latest).filter(Boolean).map((v) => [NAMES[v.type], v.type === "temperature" ? `${num(v.value)} °C` : `${num(v.value)}/min`]), ...bp]],
  ].filter(([, rows]) => rows.length);
}

export default function Record({ c, highlights, review, setup, run, busy, goTo, fix }) {
  const [focus, setFocus] = useState(null);
  useEffect(() => { setFocus(null); }, [c.id]);
  useEffect(() => { // a click anywhere except on a point clears the focus
    const clear = (e) => { if (!e.target.closest("[data-focus-row]")) setFocus(null); };
    document.addEventListener("click", clear);
    return () => document.removeEventListener("click", clear);
  }, []);

  const panel = review?.sections
    || facts(c.record, setup.options.units).map(([name, rows]) => ({ name, rows: rows.map(([label, value], i) => ({ key: `${name}:${i}`, label, value, spans: [] })) }));
  const spot = focus && panel.flatMap((s) => s.rows).find((r) => r.key === focus);
  const spans = spot?.spans.length ? spot.spans.map(([a, b]) => ({ start: a, end: b, kind: "spot" }))
    : (highlights || []).map((s) => ({ ...s, kind: "found" }));

  const next = async () => { if (await run(() => api(`/cases/${c.id}/checked`, null, "POST"))) goTo("assess"); };
  return (
    <Screen title="Did we read this right?"
      lead={c.note ? "Grey marks show the points we picked out. Click a point on the right to highlight every mention of it in the note." : "These are the values you typed in."}
      hint={c.problems?.length ? "Something needs a look first." : null} action="Looks right" onAction={next} disabled={busy} extra={<Button size="lg" variant="ghost" onClick={fix}>Fix something</Button>}>
      <div className={cn("grid items-start gap-10", c.note && "lg:grid-cols-[1fr_20rem]")}>
        {c.note && (
          <div className="order-2 rounded-3xl bg-card p-6 sm:p-9 lg:order-1">
            <div className="mb-4 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-muted-foreground" data-testid="legend">
              <span className="flex items-center gap-2"><span className="legend found" />Extracted points</span>
              {spot && <span className="flex items-center gap-2"><span className="legend spot" />{spot.label}</span>}
            </div>
            <Doc text={c.note} spans={spans} />
          </div>
        )}
        <div className="order-1 space-y-7 lg:sticky lg:top-40 lg:order-2">
          {c.problems?.map((p) => <p key={p} className="flex gap-3 rounded-2xl bg-observe-soft p-4 text-sm"><TriangleAlert className="mt-0.5 size-4 shrink-0 text-observe" />{p}</p>)}
          {panel.map(({ name, rows }) => (
            <div key={name}>
              <h3 className="mb-1.5 text-sm text-muted-foreground">{name}</h3>
              {rows.map((r) => (
                <p key={r.key} className="flex justify-between gap-4 py-0.5">
                  {r.spans.length ? (
                    <button data-focus-row onClick={() => setFocus((old) => (old === r.key ? null : r.key))}
                      className={cn("-mx-1 rounded px-1 text-left transition-colors hover:bg-white/[0.06]", focus === r.key && "bg-white/[0.08]")}
                      data-testid="fact-row">{r.label}</button>
                  ) : <span>{r.label}</span>}
                  {r.value ? <span className="text-right tabular-nums">{r.value}</span> : null}
                </p>
              ))}
            </div>
          ))}
        </div>
      </div>
    </Screen>
  );
}
