import { cn } from "cn";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { num, pct, shownTier, TIERS, troponins } from "@/lib/risk";
import Handover, { handover, PLANS } from "./Handover";
import { ecgFindings } from "./Record";
import { Part, Screen } from "./Stepper";

// Links land on the exact sentence, highlighted.
const at = (url, ...words) => `${url}#:~:text=${words.map((w) => encodeURIComponent(w).replace(/-/g, "%2D")).join(",")}`; // first words, then the last
const CATHETER = { name: "AHA and ACC guideline, 2025", url: at("https://www.ahajournals.org/doi/10.1161/CIR.0000000000001309", "In patients with non–ST-segment elevation ACS who are at intermediate or high risk of ischemic events", "reduce major adverse cardiovascular events") };
const REPEAT = { name: "AHA and ACC guideline summary, 2023", url: at("https://www.aafp.org/afp/2023/0200/practice-guidelines-chest-pain-evaluation.html", "A second high-sensitivity troponin test should be ordered one to three hours following the first") };
const RULE_OUT = { name: "ACC pathway, 2022", url: at("https://pmc.ncbi.nlm.nih.gov/articles/PMC10691881", "a 0-hour rule-out threshold of", "before cTn measurement") };

// What the guidelines say about a plan, in plain words, against this patient's own numbers.
function guideline(plan, c) {
  const trop = troponins(c.record), last = trop.at(-1), his = c.record.sex === "F" ? "Hers" : "His";
  if (plan === "treat") return { says: "Do a heart catheter test during this hospital stay, unless the risk is low.", here: `The risk here is ${pct(c.risk.probability)}.`, from: CATHETER };
  if (plan === "watch") return { says: "Repeat the troponin 1 to 3 hours after the first.", here: trop.length > 1 ? `Done at ${num(trop[1].hours)} hours.` : trop.length ? "Not done yet." : "We don't have the first yet.", from: REPEAT };
  if (plan === "rule_out") {
    const ecg = ecgFindings(c.record.ecg).length > 0;
    return { says: "One troponin can rule it out only if it's very low (usually under 5), the ECG is clear, and symptoms began 3 or more hours ago.", here: !last ? "We don't have a troponin yet." : `${his} is ${num(last.value)}${ecg ? " and the ECG isn't clear" : ""}.`, from: RULE_OUT };
  }
  return null;
}

export default function Decide({ c, run, busy, next, open, home, goTo }) {
  const done = c.outcome;
  const [plan, setPlan] = useState(c.plan || null);
  const [reason, setReason] = useState(c.plan_reason || "");
  const [edited, setEdited] = useState(null);
  const tier = shownTier(c.risk.tier, troponins(c.record).length > 0);
  const against = plan && PLANS.find(([k]) => k === plan)[2] !== tier;
  const blocked = !plan || (against && reason.trim().length < 3);
  const text = edited ?? handover(c, plan, against ? reason : "");
  const advice = guideline(plan, c);

  if (done) return (
    <Screen title={`${c.label}'s plan is set`} lead={`${PLANS.find(([k]) => k === done.plan)[1]}.`} extra={<Button size="lg" variant="ghost" disabled={busy} onClick={() => run(() => api(`/cases/${c.id}/reopen`, null, "POST"))}>Reopen</Button>}
      action={next ? `Next: ${next.label}` : "Back to patients"} onAction={() => (next ? open(next.id) : home())}><Handover value={done.handover} /></Screen>
  );

  const carryOn = async () => {
    if (plan === "treat") { if (await run(() => api(`/cases/${c.id}/plan`, { plan, reason: against ? reason : "" }))) goTo("treat"); }
    else run(() => api(`/cases/${c.id}/outcome`, { plan, reason: against ? reason : "", handover: text }));
  };

  return (
    <Screen title="What's the plan?" hint={plan && blocked ? "Say why you disagree with the score." : null} action={plan === "treat" ? "Next: medicines" : "Finish"} disabled={busy || blocked} onAction={carryOn}>
      <div className="space-y-4">
        <div role="radiogroup" aria-label="Plan" className="divide-y overflow-hidden rounded-3xl border">
          {PLANS.map(([key, name, t]) => (
            <button key={key} role="radio" aria-checked={plan === key} onClick={() => { setPlan(key); setEdited(null); }} className={cn("flex w-full items-center gap-4 px-6 py-5 text-left text-lg transition-colors", plan === key ? "bg-white/10" : "hover:bg-white/[0.04]")}>
              <span className={cn("grid size-5 shrink-0 place-items-center rounded-full border-2", plan === key ? "border-foreground" : "border-white/30")}>{plan === key && <span className="size-2.5 rounded-full bg-foreground" />}</span>
              <span className="flex-1 font-medium">{name}</span>
              {t === tier && <span className={cn("text-sm", TIERS[tier].text)}>Fits the score</span>}
            </button>
          ))}
        </div>
        {against && <Textarea autoFocus aria-label="Why" rows={2} className="rounded-3xl p-5 text-base md:text-base" placeholder="Why do you disagree with the score?" value={reason} onChange={(e) => { setReason(e.target.value); setEdited(null); }} />}
      </div>
      {advice && (
        <Part title="What the guidelines say">
          <div className="max-w-2xl">
            <p className="text-lg leading-snug">{advice.says} <span className="font-medium">{advice.here}</span></p>
            <a className="mt-2 inline-block text-sm text-muted-foreground underline underline-offset-4 hover:text-foreground" href={advice.from.url} target="_blank" rel="noreferrer">{advice.from.name}</a>
          </div>
        </Part>
      )}
      {plan && plan !== "treat" && <Handover value={text} onChange={setEdited} />}
    </Screen>
  );
}
