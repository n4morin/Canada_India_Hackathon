import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { num, pct, troponins } from "@/lib/risk";
import { ecgFindings } from "./Record";
import { Part } from "./Stepper";

export const PLANS = [["treat", "Treat as a heart attack", "act"], ["watch", "Patient at risk - active surveillance", "observe"], ["rule_out", "Rule out a heart attack", "clear"]];
const sentence = (s) => { const t = s.trim(); return t ? t + (/[.!?]$/.test(t) ? "" : ".") : ""; };
const DO = { start: (m) => `Start ${m.name.toLowerCase()}, ${m.headline}`, change: (m) => `${m.name}: ${m.headline.toLowerCase()}`, pause: (m) => `Pause ${m.name.toLowerCase()}`, stop: (m) => `Stop ${m.name.toLowerCase()}`, check: (m) => `Check ${m.name.toLowerCase()}` };

// Written from the record and the doctor's own choices. No AI, so there's nothing in it that isn't true.
export function handover(c, plan, reason) {
  const r = c.record, trop = troponins(r);
  const last = c.doctor_notes.at(-1), changed = last && c.watches.some((w) => w.note === c.doctor_notes.length - 1 && w.decision?.decision === "revise");
  const agreed = plan === "treat" && c.meds?.status === "ready" ? [...c.meds.new, ...c.meds.home].filter((m) => c.accepted?.[m.id] === "accept" && DO[m.action]).map((m) => `- ${DO[m.action](m)}`) : [];
  return [
    `${c.label}, ${num(r.age)}, ${r.sex === "M" ? "male" : "female"}.${r.admission_reasons.length ? ` Came in with ${r.admission_reasons.join(" and ").toLowerCase()}.` : ""}`,
    r.comorbidities.length ? `History: ${r.comorbidities.join(", ")}.` : "",
    r.ecg ? `ECG: ${ecgFindings(r.ecg).join(", ") || "nothing abnormal"}.` : "",
    trop.length ? `Troponin: ${trop.map((t) => `${num(t.value)} at ${num(t.hours)} h`).join(", ")} (normal below ${num(c.troponin.limit)} ng/L).` : "Troponin: not taken.",
    `Estimated risk of a heart attack: ${pct(c.risk.probability)}.`,
    last && !changed ? `\n${last.text.trim()}` : "",
    plan ? `\nDecision: ${PLANS.find(([k]) => k === plan)[1]}. ${sentence(reason)}`.trimEnd() : "",
    agreed.length ? `\nMedicines:\n${agreed.join("\n")}` : "",
  ].filter(Boolean).join("\n").replace(/\n\n\n+/g, "\n\n");
}

export default function Handover({ value, onChange }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => { try { await navigator.clipboard.writeText(value); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch { document.getElementById("handover")?.select?.(); } };
  return (
    <Part title="Handover" aside={<Button variant="outline" size="sm" onClick={copy}>{copied ? <Check /> : <Copy />}{copied ? "Copied" : "Copy"}</Button>}>
      {onChange ? <Textarea id="handover" aria-label="Handover" className="rounded-3xl bg-card p-6 text-base leading-relaxed sm:p-8 md:text-base" value={value} onChange={(e) => onChange(e.target.value)} />
        : <p className="rounded-3xl bg-card p-6 leading-relaxed whitespace-pre-wrap sm:p-8">{value}</p>}
    </Part>
  );
}
