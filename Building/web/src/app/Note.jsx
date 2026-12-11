import { LoaderCircle, PencilLine } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";

// Cohere writes the note. It only counts once the doctor says it looks right.
export function useNote(c, { ai, wanted }) {
  const [text, setText] = useState("");
  const [editing, setEditing] = useState(false);
  const [writing, setWriting] = useState(false);
  const turn = useRef(0);
  useEffect(() => {
    if (!wanted) { setText(""); setEditing(false); return; }
    if (!ai) { setEditing(true); return; }
    const mine = ++turn.current;
    setWriting(true); setEditing(false); setText("");
    api(`/cases/${c.id}/draft_note`, null, "POST").then((r) => r.text, () => "").then((got) => {
      if (mine !== turn.current) return;
      setWriting(false); setText(got);
      if (!got) setEditing(true); // they can still write it themselves
    });
    return () => { turn.current++; };
  }, [c.id, c.risk_history.length, wanted, ai]);
  return { text, setText, editing, setEditing, writing, ready: !writing && text.trim().length >= 5 };
}

// "Plan: repeat the ECG" becomes a label and its text.
export function NoteText({ text }) {
  return (
    <div className="space-y-3.5">
      {text.split("\n").map((l) => l.trim()).filter(Boolean).map((line, i) => {
        const m = /^([A-Z][A-Za-z ]{2,22}):\s*(.+)$/.exec(line);
        return (
          <motion.div key={line} initial={{ opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.22, delay: i * 0.06 }}>
            {m ? <div className="grid gap-x-6 gap-y-0.5 sm:grid-cols-[8rem_1fr]"><span className="text-muted-foreground">{m[1]}</span><span>{m[2]}</span></div> : <p className="text-lg leading-snug font-medium">{line}</p>}
          </motion.div>
        );
      })}
    </div>
  );
}

export function NoteCard({ c, note, saved, example, children }) {
  const start = () => { if (!note.text) note.setText(saved?.text || ""); note.setEditing(true); };
  return (
    <div className="rounded-3xl bg-card p-6 sm:p-8" data-testid="note">
      <div className="mb-6 flex min-h-8 flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <p className="flex items-center gap-2 text-sm text-muted-foreground">
          {note.writing ? <><LoaderCircle className="size-4 animate-spin" />Cohere is writing the note.</> : note.editing ? "" : saved ? "" : "Drafted by Cohere"}
        </p>
        {!note.writing && !note.editing && <Button variant="ghost" size="sm" onClick={start}><PencilLine />Edit</Button>}
        {note.editing && example && note.text !== example && <Button variant="ghost" size="sm" onClick={() => note.setText(example)}>Use the example note</Button>}
      </div>
      {children}
      {note.writing ? <div className="space-y-4" aria-busy="true">{[92, 78, 85, 60].map((w, i) => <motion.div key={i} className="h-4 rounded-full bg-white/10" style={{ width: `${w}%` }} animate={{ opacity: [0.35, 0.9, 0.35] }} transition={{ duration: 1.2, repeat: Infinity, delay: i * 0.12 }} />)}</div>
        : note.editing ? <Textarea autoFocus id="assessment" aria-label="Note" className="min-h-48 rounded-2xl p-4 text-base leading-relaxed md:text-base" value={note.text} onChange={(e) => note.setText(e.target.value)} />
          : <NoteText text={saved?.text || note.text} />}
    </div>
  );
}
