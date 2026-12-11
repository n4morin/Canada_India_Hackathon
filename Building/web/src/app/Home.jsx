import { cn } from "cn";
import { FileText } from "lucide-react";
import { motion } from "motion/react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import Doc from "./Doc";

// Where records arrive. Dropping a file works anywhere; this is just the obvious place.
export default function Home({ addFiles, send, busy, byHand, hasPatients }) {
  const files = useRef(null);
  const [paste, setPaste] = useState(null);
  return (
    <div className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center gap-6 p-5 pb-24 sm:p-8 sm:pb-32">
      <div>
        <h1 className="text-4xl font-medium tracking-tight text-balance">{hasPatients ? "Who's next?" : "Start with a patient's record"}</h1>
        <p className="mt-2 text-lg text-muted-foreground">We'll read it and pick out what matters.</p>
      </div>

      {paste === null ? (
        <button onClick={() => files.current.click()} className="group flex flex-col items-center gap-4 rounded-3xl border border-dashed border-white/30 px-6 py-16 transition-colors hover:border-white/60 hover:bg-white/[0.03]">
          <FileText className="size-8 text-muted-foreground transition-colors group-hover:text-foreground" />
          <span className="text-lg">Drop a file here, or <span className="underline underline-offset-4">choose one</span></span>
          <span className="text-sm text-muted-foreground">Admission notes and lab reports. PDF, Word or text.</span>
        </button>
      ) : (
        <div className="space-y-3">
          <Textarea autoFocus aria-label="Patient record" rows={12} className="max-h-[50vh] min-h-64" placeholder="Paste the admission note" value={paste} onChange={(e) => setPaste(e.target.value)} />
          <div className="flex gap-2"><Button disabled={busy || paste.trim().length < 20} onClick={() => send("/inbox/text", { text: paste })}>Read it</Button><Button variant="ghost" onClick={() => setPaste(null)}>Cancel</Button></div>
        </div>
      )}
      <input ref={files} data-testid="files" type="file" multiple hidden accept=".pdf,.docx,.txt,.md" onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />

      {paste === null && (
        <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-muted-foreground">
          <button className="hover:text-foreground" onClick={() => setPaste("")}>Paste text</button>
          <button className="hover:text-foreground" onClick={byHand}>Type it in</button>
          <button className="text-foreground underline underline-offset-4 sm:ml-auto" disabled={busy} onClick={() => send("/inbox/example/record")}>Try it with Mr. Shah</button>
        </div>
      )}
    </div>
  );
}

// The note while it's being read.
export function Reading({ job, byHand }) {
  if (!job) return <p className="p-8 text-muted-foreground">Opening.</p>;
  const failed = job.status === "error";
  return (
    <div className="mx-auto w-full max-w-5xl flex-1 px-5 pt-10 sm:px-8">
      <h1 className="text-3xl font-medium tracking-tight sm:text-4xl">{failed ? "We couldn't read this one" : `Reading ${job.label ? `${job.label}'s record` : "the record"}`}</h1>
      {failed && <div className="mt-2 flex flex-wrap items-center gap-4 text-lg text-muted-foreground">{job.error}<Button onClick={() => byHand(job.text)}>Type it in</Button></div>}
      <div className={cn("relative mt-10 max-h-[70vh] overflow-hidden rounded-3xl bg-card p-6 sm:p-10", !failed && "text-muted-foreground")}>
        <Doc text={job.text} spans={[]} />
        {!failed && <motion.div className="absolute inset-x-0 h-px bg-white/60" initial={{ top: "0%" }} animate={{ top: "100%" }} transition={{ duration: 0.9, repeat: Infinity, ease: "linear" }} />}
      </div>
    </div>
  );
}
