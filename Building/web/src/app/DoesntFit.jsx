import { cn } from "cn";
import { motion } from "motion/react";
import { useState } from "react";
import Hover from "./Hover";

const LOOK = {
  not_explained: { label: "Doesn't explain", color: "#f2f2f3", line: "decoration-white/70 decoration-2" },
  possible: { label: "Could explain", color: "#93939b", line: "decoration-dotted decoration-white/30 decoration-1" },
  explained: { label: "Explains", color: "#55555c", line: "decoration-transparent" },
};
const list = (words) => words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;
const lower = (s) => /^[A-Z][a-z]/.test(s) && !/^[A-Z][a-z][A-Z]/.test(s) ? s[0].toLowerCase() + s.slice(1) : s; // leaves ST, NT and SpO₂ alone

// The doctor's diagnosis against every finding. What it explains fades, so what's left over stands out.
export default function DoesntFit({ fit }) {
  const [chosen, setChosen] = useState(null);
  if (!fit) return null;
  const ready = fit.status === "ready";
  const d = ready && (fit.diagnoses.find((x) => x.name === chosen) || fit.diagnoses[0]);
  const left = ready && fit.findings.filter((f) => d.fits[f.id].fit === "not_explained").map((f) => lower(f.text));

  return (
    <section data-testid="fit" className="space-y-6">
      <div>
        <h3 className="text-xl font-medium tracking-tight">What doesn't fit?</h3>
        <p className="mt-1 text-muted-foreground">
          {fit.status === "loading" ? "Checking your diagnosis against every finding." : !ready ? "We couldn't check this one. Save your note again to retry." : d.yours ? `You wrote "${d.quote}".` : "Another cause to compare with yours."}
        </p>
      </div>
      {ready && (
        <div className="space-y-6">
          <div role="radiogroup" aria-label="Diagnosis" className="flex flex-wrap gap-1">
            {fit.diagnoses.map((x) => (
              <button key={x.name} role="radio" aria-checked={x === d} onClick={() => setChosen(x.name)}
                className={cn("relative h-10 rounded-full px-4 text-sm font-medium transition-colors", x === d ? "text-primary-foreground" : "text-muted-foreground hover:text-foreground")}>
                {x === d && <motion.span layoutId="diagnosis" className="absolute inset-0 rounded-full bg-primary" transition={{ duration: 0.15 }} />}
                <span className="relative">{x.name}{x.yours && <span className="font-normal opacity-60"> (yours)</span>}</span>
              </button>
            ))}
          </div>

          <p className="text-lg">
            {left.length ? <>{d.name} alone doesn't explain the <b className="font-semibold">{list(left)}</b>.</> : `${d.name} could explain everything here.`}
          </p>

          <div className="flex flex-wrap gap-x-6 gap-y-2.5 text-2xl leading-snug font-medium tracking-tight sm:text-[1.7rem]">
            {fit.findings.map((f) => {
              const v = d.fits[f.id], look = LOOK[v.fit];
              return (
                <Hover key={f.id} trigger={
                  <motion.button type="button" initial={{ opacity: 0, color: look.color }} animate={{ opacity: 1, color: look.color }} whileHover={{ color: "#f2f2f3" }} transition={{ duration: 0.18 }}
                    aria-label={`${f.text}: ${look.label}`} className={cn("text-left underline underline-offset-[6px]", look.line)}>{f.text}</motion.button>}>
                  <p className="font-medium">{look.label}</p>
                  {v.why && <p className="mt-1 text-sm">{v.why}</p>}
                  <p className="mt-2 text-sm text-muted-foreground">{f.start !== undefined ? `From the note: "${f.line}"` : f.line}</p>
                </Hover>
              );
            })}
          </div>

          <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
            {Object.values(LOOK).map((l) => <span key={l.label} style={{ color: l.color === "#55555c" ? "#73737b" : l.color }} className={cn("underline underline-offset-4", l.line)}>{l.label}</span>)}
          </div>
        </div>
      )}
    </section>
  );
}
