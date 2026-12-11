import { cn } from "cn";
import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { num, pct, shownTier, TIERS, troponins } from "@/lib/risk";
import { ecgFindings } from "./Record";
import { Part, Screen } from "./Stepper";

const PLANS = [["treat", "Treat as a heart attack", "act"], ["watch", "Keep watching", "observe"], ["rule_out", "Rule out a heart attack", "clear"]];
const TOPICS = { treat: ["rule_in", "ecg"], watch: ["repeat_troponin", "observe"], rule_out: ["rule_out"] };
const sentence = (s) => { const t = s.trim(); return t ? t + (/[.!?]$/.test(t) ? "" : ".") : ""; };

// Written from the record, word for word. No AI, so there's nothing in it that isn't true.
function handover(c, plan, reason) {
  const r = c.record, trop = troponins(r);
  const last = c.doctor_notes.at(-1), changed = last && c.watches.some((w) => w.note === c.doctor_notes.length - 1 && w.decision?.decision === "revise");
  return [
    `${c.label}, ${num(r.age)}, ${r.sex === "M" ? "male" : "female"}.${r.admission_reasons.length ? ` Came in with ${r.admission_reasons.join(" and ").toLowerCase()}.` : ""}`,
    r.comorbidities.length ? `History: ${r.comorbidities.join(", ")}.` : "",
    r.ecg ? `ECG: ${ecgFindings(r.ecg).join(", ") || "nothing abnormal"}.` : "",
    trop.length ? `Troponin: ${trop.map((t) => `${num(t.value)} at ${num(t.hours)} h`).join(", ")} (normal below ${num(c.troponin.limit)} ng/L).` : "Troponin: not taken.",
    `Estimated risk of a heart attack: ${pct(c.risk.probability)}.`,
    last && !changed ? `\nAssessment:\n${last.text.trim()}` : "",
    plan ? `\nPlan: ${PLANS.find(([k]) => k === plan)[1]}. ${sentence(reason)}`.trimEnd() : "",
  ].filter(Boolean).join("\n").replace(/\n\n\n+/g, "\n\n");
}

export default function Decide({ c, run, busy, setup, next, open, home }) {
  const done = c.outcome;
  const [plan, setPlan] = useState(null);
  const [reason, setReason] = useState("");
  const [edited, setEdited] = useState(null);
  const [copied, setCopied] = useState(false);
  const tier = shownTier(c.risk.tier, troponins(c.record).length > 0);
  const against = plan && PLANS.find(([k]) => k === plan)[2] !== tier;
  const text = done?.handover || edited || handover(c, plan, reason);
  const copy = async () => { try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch { document.getElementById("handover")?.select(); } };

  const taking = (c.findings || []).filter((f) => f.category === "medication").map((f) => f.quote);
  const allergies = (c.findings || []).filter((f) => f.category === "allergy").map((f) => f.quote);
  const creatinine = c.record.labs.filter((l) => l.test === "creatinine").sort((a, b) => a.hours - b.hours).at(-1);
  const kidney = c.record.comorbidities.includes("Chronic kidney disease");
  const passages = plan ? setup.guidelines.filter((g) => TOPICS[plan].includes(g.topic) && !(g.topic === "ecg" && c.record.ecg)) : [];
  const copyButton = <Button variant="outline" size="sm" onClick={copy}>{copied ? <Check /> : <Copy />}{copied ? "Copied" : "Copy"}</Button>;

  if (done) return (
    <Screen title={`${c.label} is finished`} lead={`Plan: ${PLANS.find(([k]) => k === done.plan)[1].toLowerCase()}.`} extra={<Button size="lg" variant="ghost" disabled={busy} onClick={() => run(() => api(`/cases/${c.id}/reopen`, null, "POST"))}>Reopen</Button>}
      action={next ? `Next: ${next.label}` : "Back to patients"} onAction={() => (next ? open(next.id) : home())}>
      <Part title="Handover" aside={copyButton}><p className="rounded-3xl bg-card p-6 leading-relaxed whitespace-pre-wrap sm:p-8">{text}</p></Part>
    </Screen>
  );

  return (
    <Screen title="What's the plan?" hint={!plan ? "Pick one to carry on." : against && reason.trim().length < 3 ? "Say why you disagree with the score." : null} action="Finish" disabled={busy || !plan || (against && reason.trim().length < 3)}
      onAction={() => run(() => api(`/cases/${c.id}/outcome`, { plan, reason: against ? reason : "", handover: text }))}>
      <div className="space-y-4">
        <div role="radiogroup" aria-label="Plan" className="divide-y overflow-hidden rounded-3xl border">
          {PLANS.map(([key, name, t]) => (
            <button key={key} role="radio" aria-checked={plan === key} onClick={() => { setPlan(key); setEdited(null); }} className={cn("flex w-full items-center gap-4 px-6 py-5 text-left text-lg transition-colors", plan === key ? "bg-white/10" : "hover:bg-white/[0.04]")}>
              <span className={cn("grid size-5 shrink-0 place-items-center rounded-full border-2", plan === key ? "border-foreground" : "border-white/30")}>{plan === key && <span className="size-2.5 rounded-full bg-foreground" />}</span>
              <span className="flex-1 font-medium">{name}</span>
              {t === tier && <span className={cn("text-sm", TIERS[tier].text)}>Fits the {pct(c.risk.probability)} risk</span>}
            </button>
          ))}
        </div>
        {against && <Textarea autoFocus aria-label="Why" rows={2} className="rounded-3xl p-5 text-base md:text-base" placeholder="Why do you disagree with the score? We learn from this." value={reason} onChange={(e) => { setReason(e.target.value); setEdited(null); }} />}
      </div>

      {(taking.length > 0 || kidney || allergies.length > 0) && (
        <Part title="Before you order anything">
          <dl className="grid gap-x-10 gap-y-5 sm:grid-cols-[10rem_1fr]">
            {kidney && <><dt className="text-muted-foreground">Weak kidneys</dt><dd>{["Chronic kidney disease", creatinine && `creatinine ${num(creatinine.value)} µmol/L`].filter(Boolean).join(", ")}</dd></>}
            {taking.length > 0 && <><dt className="text-muted-foreground">Already takes</dt><dd className="sm:columns-2 sm:gap-8">{taking.map((m) => <p key={m} className="break-inside-avoid pb-0.5">{m}</p>)}</dd></>}
            {allergies.length > 0 && <><dt className="text-muted-foreground">Allergies</dt><dd>{allergies.join(", ")}</dd></>}
          </dl>
        </Part>
      )}

      {passages.length > 0 && (
        <Part title="What the guidelines say">
          {passages.slice(0, 2).map((g) => <p key={g.id} className="max-w-3xl">"{g.quote}" <a className="text-muted-foreground underline underline-offset-4" href={g.url} target="_blank" rel="noreferrer">{g.org}, {g.year}</a></p>)}
        </Part>
      )}

      {plan && (
        <Part title="Handover" aside={copyButton}>
          <Textarea id="handover" aria-label="Handover" className="rounded-3xl bg-card p-6 text-base leading-relaxed sm:p-8 md:text-base" value={text} onChange={(e) => setEdited(e.target.value)} />
        </Part>
      )}
    </Screen>
  );
}
