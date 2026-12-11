import { cn } from "cn";
import { HeartPulse, LoaderCircle, Plus, X } from "lucide-react";
import { motion } from "motion/react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { pct, shownTier, TIERS } from "@/lib/risk";

const NEXT = { record: "Check the record", assess: "Check the note", decide: "Decide", treat: "Choose medicines", done: "Plan set" };
const whatsNext = (r) => r.step === "retest" ? (r.unresolved ? "The note needs updating" : "Waiting for repeat troponin") : NEXT[r.step];
const GROUPS = [
  ["Needs you", (r) => r.step !== "done" && (r.step !== "retest" || r.unresolved)],
  ["Waiting", (r) => r.step === "retest" && !r.unresolved],
  ["Done", (r) => r.step === "done"],
];

// The patient list, sorted by what the doctor has to do rather than by numbers.
export default function Sidebar({ rows, jobs, place, go, open, show, close, dismiss }) {
  const [search, setSearch] = useState("");
  const found = rows.filter((r) => r.label.toLowerCase().includes(search.trim().toLowerCase())).sort((a, b) => b.unresolved - a.unresolved || b.probability - a.probability);
  const reading = jobs.filter((j) => j.status === "reading" && j.kind === "record"), failed = jobs.filter((j) => j.status === "error");
  const item = "flex w-full items-center gap-3 rounded-2xl px-3 py-2.5 text-left transition-colors";

  return (
    <>
      {show && <button className="fixed inset-0 z-30 bg-black/60 lg:hidden" aria-label="Close" onClick={close} />}
      <aside className={cn("fixed inset-y-0 left-0 z-40 flex w-72 shrink-0 flex-col gap-6 border-r bg-background p-4 transition-transform duration-150 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0", !show && "-translate-x-full")}>
        <button className="flex items-center gap-3 px-2 pt-1 text-left" onClick={() => go({ kind: "home" })}>
          <HeartPulse className="size-6 shrink-0" />
          <span><span className="block text-lg leading-tight font-semibold tracking-tight">CARE</span><span className="block text-xs text-muted-foreground">Coronary Attack Risk Evaluator</span></span>
        </button>
        <Button onClick={() => go({ kind: "home" })}><Plus />New patient</Button>
        {rows.length > 6 && <Input type="search" aria-label="Search patients" placeholder="Search" value={search} onChange={(e) => setSearch(e.target.value)} />}

        <nav className="-mx-1 flex-1 space-y-6 overflow-y-auto px-1">
          {!rows.length && !reading.length && <p className="px-3 text-sm text-muted-foreground">No patients yet.</p>}
          {(reading.length > 0 || failed.length > 0) && (
            <div className="space-y-0.5">
              <p className="px-3 pb-1.5 text-sm text-muted-foreground">Arriving</p>
              {reading.map((j) => <button key={j.id} className={cn(item, place.id === j.id ? "bg-white/10" : "hover:bg-white/5")} onClick={() => go({ kind: "job", id: j.id })}><LoaderCircle className="size-4 animate-spin text-muted-foreground" /><span className="min-w-0 flex-1 truncate">{j.label || j.source}</span><span className="text-sm text-muted-foreground">Reading</span></button>)}
              {failed.map((j) => (
                <div key={j.id} className={cn(item, "items-start hover:bg-white/5")}>
                  <button className="min-w-0 flex-1 text-left" onClick={() => go({ kind: "job", id: j.id })}><span className="block truncate">{j.label || j.source}</span><span className="block text-sm text-muted-foreground">{j.error}</span></button>
                  <button aria-label="Dismiss" className="mt-1 text-muted-foreground hover:text-foreground" onClick={() => dismiss(j.id)}><X className="size-4" /></button>
                </div>
              ))}
            </div>
          )}
          {GROUPS.map(([name, fits]) => {
            const mine = found.filter(fits);
            return mine.length > 0 && (
              <div key={name} className="space-y-0.5">
                <p className="px-3 pb-1.5 text-sm text-muted-foreground">{name}</p>
                {mine.map((r) => {
                  const tier = shownTier(r.tier, r.has_troponin);
                  return (
                    <motion.button layout="position" transition={{ duration: 0.15 }} key={r.id} onClick={() => open(r.id)} aria-current={r.id === place.id} className={cn(item, r.id === place.id ? "bg-white/10" : "hover:bg-white/5")}>
                      <span className="min-w-0 flex-1"><span className="block truncate">{r.label}</span><span className={cn("block truncate text-sm", r.unresolved && r.step !== "done" ? "text-act" : "text-muted-foreground")}>{whatsNext(r)}</span></span>
                      <span className={cn("text-sm tabular-nums", TIERS[tier].text)} title={TIERS[tier].label}>{pct(r.probability)}</span>
                    </motion.button>
                  );
                })}
              </div>
            );
          })}
        </nav>
        <button className={cn(item, "text-sm text-muted-foreground hover:bg-white/5", place.kind === "log" && "bg-white/10 text-foreground")} onClick={() => go({ kind: "log" })}>Where doctors disagreed</button>
      </aside>
    </>
  );
}
