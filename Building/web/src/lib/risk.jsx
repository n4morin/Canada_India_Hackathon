import { cn } from "cn";
import { Badge } from "@/components/ui/badge";

export const pct = (p) => `${(p * 100).toFixed(p < 0.1 ? 1 : 0)}%`;
export const num = (v) => (Number.isInteger(v) ? String(v) : String(Math.round(v * 100) / 100));

// Red, amber and green are used for these three levels and nothing else.
export const TIERS = {
  act: { label: "Rule-in", mark: "▲", text: "text-act", soft: "bg-act-soft", solid: "bg-act", border: "border-t-act" },
  observe: { label: "Observe", mark: "◆", text: "text-observe", soft: "bg-observe-soft", solid: "bg-observe", border: "border-t-observe" },
  clear: { label: "Rule-out", mark: "●", text: "text-clear", soft: "bg-clear-soft", solid: "bg-clear", border: "border-t-clear" },
};

// The model can score someone low before any troponin exists. Never show that as rule-out.
export const shownTier = (tier, hasTroponin) => (tier === "clear" && !hasTroponin ? "observe" : tier);

export const troponins = (record) => record.labs.filter((l) => l.test === "troponin").sort((a, b) => a.hours - b.hours);

export function TierBadge({ tier, className }) {
  const t = TIERS[tier];
  return (
    <Badge variant="outline" className={cn("gap-1.5 border-transparent text-sm font-medium", t.soft, t.text, className)}>
      <span aria-hidden="true">{t.mark}</span>
      {t.label}
    </Badge>
  );
}
