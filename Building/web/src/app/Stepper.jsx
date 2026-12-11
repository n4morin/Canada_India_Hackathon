import { cn } from "cn";
import { Check } from "lucide-react";
import { motion } from "motion/react";
import { Button } from "@/components/ui/button";

export const STEPS = [["record", "Record"], ["assess", "Assess"], ["retest", "Repeat troponin", "Repeat"], ["decide", "Decide"], ["treat", "Treat"]];
const place = (step) => step === "done" ? STEPS.length : STEPS.findIndex(([k]) => k === step);

// Where this patient is on the path. Any step can be looked at.
export default function Stepper({ at, reached, go }) {
  const now = place(reached);
  return (
    <nav aria-label="Steps" className="mx-auto flex max-w-5xl gap-2 px-5 sm:px-8">
      {STEPS.map(([key, label, short], i) => (
        <button key={key} onClick={() => go(key)} aria-current={at === key ? "step" : undefined}
          className={cn("relative flex min-w-0 flex-auto items-center gap-2 py-3 text-sm transition-colors", at === key ? "text-foreground" : "text-muted-foreground hover:text-foreground")}>
          <span className={cn("hidden size-5 shrink-0 place-items-center rounded-full text-xs sm:grid", i < now ? "bg-white/15 text-foreground" : i === now ? "bg-primary text-primary-foreground" : "border border-white/15")}>{i < now ? <Check className="size-3" /> : i + 1}</span>
          <span className={cn("truncate", short && "max-sm:hidden")}>{label}</span>{short && <span className="sm:hidden">{short}</span>}
          <span className="absolute inset-x-0 bottom-0 h-0.5 rounded-full bg-white/[0.07]" />
          {at === key && <motion.span layoutId="step" className="absolute inset-x-0 bottom-0 h-0.5 rounded-full bg-foreground" transition={{ duration: 0.18 }} />}
        </button>
      ))}
    </nav>
  );
}

// Every step is laid out the same way: one question at the top, one thing to press at the bottom.
export function Screen({ title, lead, children, hint, action, onAction, disabled, quiet, extra }) {
  return (
    <>
      <div className="mx-auto w-full max-w-5xl flex-1 px-5 pt-10 pb-16 sm:px-8">
        <h2 className="text-3xl font-medium tracking-tight text-balance sm:text-4xl">{title}</h2>
        {lead && <p className="mt-2 max-w-2xl text-lg text-muted-foreground">{lead}</p>}
        <div className="mt-10 space-y-14">{children}</div>
      </div>
      <div className="sticky bottom-0 z-10 border-t bg-background">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-end gap-x-4 gap-y-2 px-5 py-4 sm:px-8">
          {hint && <p className="mr-auto text-sm text-muted-foreground">{hint}</p>}
          {extra}
          {action && <Button size="lg" variant={quiet ? "outline" : "default"} disabled={disabled} onClick={onAction}>{action}</Button>}
        </div>
      </div>
    </>
  );
}

export function Part({ title, aside, children, ...rest }) {
  return (
    <section className="space-y-5" {...rest}>
      {(title || aside) && <div className="flex flex-wrap items-center justify-between gap-3">{title && <h3 className="text-xl font-medium tracking-tight">{title}</h3>}{aside}</div>}
      {children}
    </section>
  );
}
