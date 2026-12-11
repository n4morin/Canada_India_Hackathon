import { cn } from "cn";
import { useState } from "react";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { pct, shownTier, TierBadge, TIERS, troponins } from "@/lib/risk";
import Hover from "./Hover";

const STEPS = {
  clear: ["Consider the rule-out pathway; confirm timing from symptom onset.", ["rule_out"]],
  observe: ["Observe and repeat troponin.", ["observe", "repeat_troponin"]],
  act: ["Urgent clinician review.", ["rule_in", "ecg"]],
};

// Three equal bands, so the very small rule-out range is still visible.
function Scale({ probability, range, thresholds, tier }) {
  const { clear_below: lo, act_at_or_above: hi } = thresholds;
  const at = (p) => (p < lo ? (p / lo) * 33.3 : p < hi ? 33.3 + ((p - lo) / (hi - lo)) * 33.3 : 66.6 + ((p - hi) / (1 - hi)) * 33.4);
  return (
    <div>
      <div className="relative h-4">
        <div className="absolute inset-0 grid grid-cols-3 overflow-hidden rounded-full">
          {["clear", "observe", "act"].map((k) => <div key={k} className={k === tier ? TIERS[k].solid : TIERS[k].soft} />)}
        </div>
        <div className="absolute top-1/2 h-1 -translate-y-1/2 rounded bg-foreground/60" style={{ left: `${at(range.low)}%`, width: `${Math.max(0.5, at(range.high) - at(range.low))}%` }} />
        <div className="absolute -top-1 h-6 w-1.5 -translate-x-1/2 rounded bg-foreground ring-2 ring-card transition-all duration-500" style={{ left: `${at(probability)}%` }} />
      </div>
      <div className="mt-1.5 grid grid-cols-3 text-xs text-muted-foreground">
        <span>Rule-out under {pct(lo)}</span><span className="text-center">Observe</span><span className="text-right">Rule-in from {pct(hi)}</span>
      </div>
    </div>
  );
}

// A rule of this screen, not a clinical standard; the hover text states it.
function confidenceOf(risk, record, explanation) {
  const { low, high } = explanation.range;
  const t = explanation.thresholds;
  const crosses = [t.clear_below, t.act_at_or_above].some((c) => low < c && high >= c);
  if (!troponins(record).length || crosses) return "Low";
  return risk.missing.length ? "Moderate" : "High";
}

export default function RiskCard({ c, view, whatif, guidelines, run }) {
  const { risk, record, explanation } = view;
  const tier = shownTier(risk.tier, troponins(record).length > 0);
  const [step, topics] = STEPS[tier];
  const passages = guidelines.filter((g) => topics.includes(g.topic));
  const [over, setOver] = useState({ tier: "observe", reason: "" });

  return (
    <Card className={cn("border-t-8 transition-colors", TIERS[tier].border)}>
      <CardContent className="space-y-4">
        {whatif && <Badge variant="secondary">What-if values, record unchanged</Badge>}
        <div className="flex items-center justify-between gap-2"><TierBadge tier={tier} className="text-base" /><span className="text-sm text-muted-foreground">Model risk of heart attack</span></div>
        <div data-testid="risk" className={cn("text-7xl font-extrabold tabular-nums transition-colors", TIERS[tier].text)}>{pct(risk.probability)}</div>
        <Scale probability={risk.probability} range={explanation.range} thresholds={explanation.thresholds} tier={tier} />
        <Hover trigger={
          <button className="flex w-full flex-wrap items-center justify-between gap-1 rounded-md border p-2 text-left text-sm hover:bg-accent">
            <span>Confidence: <b>{confidenceOf(risk, record, explanation)}</b></span>
            <span className="text-muted-foreground">sub-models {pct(explanation.range.low)} to {pct(explanation.range.high)}</span>
          </button>}>
          <p className="text-sm">The range is the lowest and highest risk across the model's 8 boosting sub-models. It is not a statistical confidence interval.</p>
          <p className="mt-2 text-sm">Low: no troponin, or the range crosses a cutoff. Moderate: some information is missing. High: neither.</p>
          <p className="mt-2 text-sm text-muted-foreground">Logistic model {pct(explanation.components.logistic)}, boosting model {pct(explanation.components.ebm)}.</p>
        </Hover>
        <p className="text-sm text-muted-foreground">Higher than {risk.percentile}% of patients in the model's data.</p>
        {tier !== risk.tier && <Alert><AlertDescription>The model scores this low, but there is no troponin, so it is not shown as rule-out.</AlertDescription></Alert>}
        {risk.missing.map((m) => <Alert key={m}><AlertDescription>{m}</AlertDescription></Alert>)}
        {c.override && !whatif && <Alert><AlertTitle>Overridden to {TIERS[c.override.tier].label} by {c.override.author}</AlertTitle><AlertDescription>{c.override.reason}</AlertDescription></Alert>}
        <div>
          <h3 className="font-semibold">Next step</h3>
          <p>{step}</p>
        </div>
        <Accordion type="multiple">
          {passages.map((g) => (
            <AccordionItem key={g.id} value={g.id}>
              <AccordionTrigger><span className="flex items-center gap-2"><Badge variant="outline">{g.org}</Badge>{g.section || g.title}</span></AccordionTrigger>
              <AccordionContent className="space-y-2">
                <p>"{g.quote}"</p><p className="text-muted-foreground">{g.summary}</p>
                <a className="underline" href={g.url} target="_blank" rel="noreferrer">Source, {g.year}</a>
              </AccordionContent>
            </AccordionItem>
          ))}
          <AccordionItem value="override">
            <AccordionTrigger>Override</AccordionTrigger>
            <AccordionContent className="space-y-2">
              <Select value={over.tier} onValueChange={(v) => setOver({ ...over, tier: v })}>
                <SelectTrigger aria-label="Override to" className="w-full"><SelectValue /></SelectTrigger>
                <SelectContent>{Object.entries(TIERS).map(([k, v]) => <SelectItem key={k} value={k}>{v.label}</SelectItem>)}</SelectContent>
              </Select>
              <Textarea aria-label="Override reason" placeholder="Reason (required)" value={over.reason} onChange={(e) => setOver({ ...over, reason: e.target.value })} />
              <Button disabled={over.reason.trim().length < 3} onClick={() => run(async () => { await api(`/cases/${c.id}/override`, over); setOver({ tier: "observe", reason: "" }); })}>Save override</Button>
            </AccordionContent>
          </AccordionItem>
        </Accordion>
      </CardContent>
    </Card>
  );
}
