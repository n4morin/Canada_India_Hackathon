import { TriangleAlert } from "lucide-react";
import { motion } from "motion/react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { cn } from "cn";
import { num } from "@/lib/risk";
import Marked from "./Marked";

const STATUS = { waiting: "We're watching this", holds: "Still holds", broken: "No longer holds", overdue: "Overdue", not_checkable: "We can't check this" };
const isRevised = (c, i) => c.watches.some((w) => w.note === i && w.decision?.decision === "revise") && i < c.doctor_notes.length - 1;

// The doctor writes as usual. Nothing happens until a result contradicts what they wrote.
export default function Note({ c, broken, run, busy, placeholder, example }) {
  const [draft, setDraft] = useState("");
  const [open, setOpen] = useState(false);
  const [copyStatus, setCopyStatus] = useState("");
  const box = useRef(null);
  const isBroken = (w) => broken.some((b) => b.id === w.id);
  const reasons = [...new Set(broken.map((w) => w.fact))];
  const writing = open || !c.doctor_notes.length;

  const decide = (decision) => run(async () => {
    for (const w of broken) await api(`/cases/${c.id}/watches/${w.id}/decision`, { decision });
    if (decision === "revise") { setOpen(true); setTimeout(() => box.current?.focus(), 50); }
  });
  const save = async () => { if (await run(() => api(`/cases/${c.id}/doctor_notes`, { text: draft }))) { setDraft(""); setOpen(false); } };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(draft);
      setCopyStatus("Copied");
    } catch {
      setCopyStatus("Could not copy note.");
    }
  };

  return (
    <div className="space-y-5" data-testid={broken.length ? "broken" : "note"}>
      {broken.length > 0 && (
        <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }} className="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-3xl bg-act-soft p-5">
          <TriangleAlert className="size-5 shrink-0 text-act" />
          <div className="min-w-0 flex-1 basis-56">
            <p className="text-lg font-medium">This goes against what you wrote.</p>
            {reasons.map((f) => <p key={f} className="text-[#ffdfe3]">{f}.</p>)}
          </div>
          <div className="flex flex-wrap gap-2"><Button disabled={busy} onClick={() => decide("revise")}>Change my note</Button><Button variant="outline" disabled={busy} onClick={() => decide("stand_by")}>I stand by it</Button></div>
        </motion.div>
      )}

      {c.doctor_notes.map((n, i) => (
        <div key={i} className={cn("space-y-1 transition-opacity", isRevised(c, i) && "opacity-45")}>
          <p className="text-sm text-muted-foreground">{i ? `Added at ${num(n.hours)} h` : `Written at ${num(n.hours)} h`}{isRevised(c, i) && ", since changed"}</p>
          <Marked className="text-lg leading-9" text={n.text.trim()} spans={c.watches.filter((w) => w.note === i).map((w) => ({ ...w, title: w.decision ? (w.decision.decision === "revise" ? "You're changing this" : "You stood by this") : STATUS[w.status], strong: isBroken(w) }))} />
        </div>
      ))}

      {writing ? (
        <div className="space-y-3">
          <Textarea ref={box} id="assessment" aria-label="Your assessment" rows={5} className="min-h-36 rounded-3xl p-5 text-lg leading-relaxed md:text-lg" placeholder={placeholder || "What do you think now?"} value={draft} onChange={(e) => setDraft(e.target.value)} />
          <div className="flex flex-wrap items-center gap-2">
            <Button disabled={busy || draft.trim().length < 5} onClick={save}>{busy ? "Saving" : "Save note"}</Button>
            {c.doctor_notes.length > 0 && <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>}
            {example && !draft && <Button variant="ghost" onClick={() => setDraft(example)}>Use the example note</Button>}
            {example && <Button variant="outline" disabled={draft.trim().length < 5} onClick={copy}>Copy note</Button>}
            {example && <span role="status" className="text-sm text-muted-foreground">{copyStatus}</span>}
          </div>
        </div>
      ) : <Button variant="outline" size="sm" onClick={() => { setOpen(true); setTimeout(() => box.current?.focus(), 50); }}>Add to your note</Button>}
    </div>
  );
}
