import { cn } from "cn";
import { ArrowDownLeft, ArrowRight, ArrowUp, ArrowUpRight, Check, ChevronDown, LoaderCircle, Pause, Plus, TriangleAlert, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import Handover, { handover } from "./Handover";
import { Part, Screen } from "./Stepper";

const WHEN = { now: "Start now", "at the catheter test": "Start at the catheter test", "before going home": "Start before going home", "only if needed": "Only if needed" };
// Green comes in, red goes out, amber changes. Everything else stays grey.
const KIND = {
  start: { word: "New", icon: Plus, dot: "bg-clear text-black", text: "text-clear" },
  change: { word: "Change", icon: ArrowUp, dot: "bg-observe text-black", text: "text-observe" },
  check: { word: "Check", icon: TriangleAlert, dot: "bg-observe text-black", text: "text-observe" },
  pause: { word: "Pause", icon: Pause, dot: "bg-act text-black", text: "text-act" },
  stop: { word: "Stop", icon: X, dot: "bg-act text-black", text: "text-act" },
  keep: { word: "Same", icon: Check, dot: "text-muted-foreground", text: "text-muted-foreground" },
};
const GROUPS = [
  { key: "in", title: "Coming in", short: "coming in", is: ["start"], tint: "bg-clear-soft", edge: "border-clear/30", text: "text-clear", icon: ArrowDownLeft },
  { key: "out", title: "Going out", short: "going out", is: ["stop", "pause"], tint: "bg-act-soft", edge: "border-act/30", text: "text-act", icon: ArrowUpRight },
  { key: "change", title: "Changing", short: "changing", is: ["change", "check"], tint: "bg-observe-soft", edge: "border-observe/30", text: "text-observe", icon: ArrowUp },
];
const STEPS = [["read", "Reading what they take", "Command"], ["find", "Finding the guidelines", "Embed and Rerank"], ["decide", "Deciding on each medicine", "Command"], ["check", "Checking it's safe", ""]];

// Cohere at work. Each line lights up when the server really gets to it.
function Working({ step }) {
  const now = Math.max(0, STEPS.findIndex(([k]) => k === step));
  return (
    <ol className="max-w-xl space-y-1" aria-busy="true">
      {STEPS.map(([k, what, who], i) => (
        <li key={k} className={cn("flex items-center gap-4 rounded-3xl px-5 py-4 transition-all duration-200", i === now && "bg-white/[0.06]", i > now && "opacity-35")}>
          <span className={cn("grid size-9 place-items-center rounded-full", i < now ? "bg-primary text-primary-foreground" : "bg-white/10")}>{i < now ? <Check className="size-4" /> : i === now ? <LoaderCircle className="size-4 animate-spin" /> : i + 1}</span>
          <span className="flex-1 text-lg">{what}</span>
          <span className="text-sm text-muted-foreground">{i < 3 && "Cohere "}{who}</span>
        </li>
      ))}
    </ol>
  );
}

function Why({ m }) {
  return (
    <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.16 }} className="overflow-hidden">
      <div className="grid gap-x-12 gap-y-5 px-5 pb-6 sm:px-6 md:grid-cols-2">
        <div className="space-y-4">
          {m.why && <p className="text-lg leading-snug">{m.why}</p>}
          {m.facts.length > 0 && <div><p className="mb-1.5 text-sm text-muted-foreground">Because of</p><ul className="space-y-1">{m.facts.map((f) => <li key={f}>{f}</li>)}</ul></div>}
          {m.watch && <div><p className="mb-1 text-sm text-muted-foreground">Watch for</p><p>{m.watch}</p></div>}
        </div>
        <div className="space-y-3">
          {m.source ? (
            <figure className="border-l-2 border-white/20 pl-5">
              <blockquote className="leading-relaxed">"{m.source.quote}"</blockquote>
              <figcaption className="mt-2 text-sm text-muted-foreground">
                <a className="underline underline-offset-4 hover:text-foreground" href={m.source.url} target="_blank" rel="noreferrer">{m.source.org}{m.source.year && `, ${m.source.year}`}</a>{m.source.section && `. ${m.source.section}`}
              </figcaption>
            </figure>
          ) : null}
          {m.also && (
            <figure className="border-l-2 border-white/20 pl-5">
              {m.also.note && <p className="mb-1 text-sm font-medium">{m.also.note}</p>}
              <blockquote className="leading-relaxed">"{m.also.quote}"</blockquote>
              <figcaption className="mt-2 text-sm text-muted-foreground"><a className="underline underline-offset-4 hover:text-foreground" href={m.also.url} target="_blank" rel="noreferrer">{m.also.org}{m.also.year && `, ${m.also.year}`}</a></figcaption>
            </figure>
          )}
        </div>
      </div>
    </motion.div>
  );
}

function Row({ m, open, toggle, choice, choose, quiet, i }) {
  const { word, icon: Icon, dot } = KIND[m.action];
  const isNew = m.action === "start", off = m.action === "pause" || m.action === "stop", skipped = choice === "skip";
  return (
    <motion.div layout="position" initial={{ opacity: 0, y: 8 }} animate={{ opacity: skipped ? 0.4 : 1, y: 0 }} transition={{ duration: 0.16, delay: Math.min(0.2, i * 0.025) }} className={cn("transition-colors", open && "bg-black/25")} data-medicine={m.name}>
      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 px-5 py-4 sm:px-6 md:grid-cols-[minmax(0,1fr)_2rem_minmax(0,1.35fr)_auto]">
        <button type="button" aria-expanded={open} onClick={toggle} className="col-span-1 min-w-0 text-left md:contents">
          <span className={cn("hidden min-w-0 md:block", isNew && "text-muted-foreground/60")}>
            {isNew ? "Not taking" : <><span className="block truncate">{m.name}</span><span className="block truncate text-sm text-muted-foreground">{m.taking}</span></>}
          </span>
          <ArrowRight className={cn("hidden size-4 md:block", quiet ? "text-white/15" : KIND[m.action].text)} />
          <span className="flex min-w-0 items-center gap-3.5">
            <span className={cn("grid size-9 shrink-0 place-items-center rounded-full", dot)}><Icon className="size-4" /></span>
            <span className="min-w-0 text-left">
              <span className={cn("block truncate", quiet ? "text-muted-foreground" : "font-medium", off && "line-through decoration-act decoration-2")}>{m.name}</span>
              <span className="block text-sm text-muted-foreground"><span className="sr-only">{word}. </span>{isNew ? `${WHEN[m.headline] || m.headline}${m.does ? `. ${m.does}` : ""}` : m.headline}</span>
            </span>
            <ChevronDown className={cn("ml-auto size-4 shrink-0 text-muted-foreground transition-transform duration-150", open && "rotate-180")} />
          </span>
        </button>
        <span className="flex w-24 justify-end gap-1">
          {!quiet && (choice === "accept"
            ? <Button size="sm" variant="ghost" onClick={() => choose("none")}><Check />Yes</Button>
            : skipped ? <Button size="sm" variant="ghost" onClick={() => choose("none")}>Skipped</Button>
              : <><Button size="icon-sm" variant="ghost" aria-label={`Skip ${m.name}`} onClick={() => choose("skip")}><X /></Button><Button size="sm" onClick={() => choose("accept")}>Yes</Button></>)}
        </span>
      </div>
      <AnimatePresence initial={false}>{open && <Why m={m} />}</AnimatePresence>
    </motion.div>
  );
}

const Head = () => <div className="hidden grid-cols-[minmax(0,1fr)_2rem_minmax(0,1.35fr)_6rem] gap-x-4 px-6 text-sm text-muted-foreground md:grid"><span>Before</span><span /><span className="pl-12">Now</span><span /></div>;

export default function Treat({ c, run, busy, next, open: openCase, home }) {
  const [open, setOpen] = useState(null);
  const [text, setText] = useState(null);
  const meds = c.meds, ready = meds?.status === "ready", chosen = c.accepted || {};
  useEffect(() => { if (!c.outcome) api(`/cases/${c.id}/medicines`, null, "POST").catch(() => {}); }, [c.id, c.risk_history.length, c.outcome]);

  const changes = ready ? [...meds.new, ...meds.home.filter((m) => m.action !== "keep")] : [];
  const same = ready ? meds.home.filter((m) => m.action === "keep") : [];
  const left = changes.filter((m) => !chosen[m.id]);
  const choose = (id, choice) => run(() => api(`/cases/${c.id}/medicines/choice`, { id, choice }));
  const all = () => run(async () => { for (const m of left) await api(`/cases/${c.id}/medicines/choice`, { id: m.id, choice: "accept" }); });
  const row = (m, i, quiet) => <Row key={m.id} i={i} m={m} quiet={quiet} open={open === m.id} toggle={() => setOpen(open === m.id ? null : m.id)} choice={chosen[m.id]} choose={(x) => choose(m.id, x)} />;
  const female = c.record.sex === "F";
  const note = text ?? handover(c, "treat", c.plan_reason || "");

  if (c.outcome) return (
    <Screen title={`${c.label}'s plan is set`} lead="Treat as a heart attack." extra={<Button size="lg" variant="ghost" disabled={busy} onClick={() => run(() => api(`/cases/${c.id}/reopen`, null, "POST"))}>Reopen</Button>}
      action={next ? `Next: ${next.label}` : "Back to patients"} onAction={() => (next ? openCase(next.id) : home())}><Handover value={c.outcome.handover} /></Screen>
  );

  return (
    <Screen title={`What ${female ? "she" : "he"} takes, and what ${female ? "she" : "he"} needs`} lead={ready ? "Click any medicine to see why." : null}
      hint={left.length ? `${left.length} still ${left.length === 1 ? "needs" : "need"} a yes or no.` : null} action="Finish" disabled={busy || !ready && meds?.status !== "error"}
      onAction={() => run(() => api(`/cases/${c.id}/outcome`, { plan: "treat", reason: c.plan_reason || "", handover: note }))}>
      {meds?.status === "error" && <p className="text-lg">{meds.error}</p>}
      {!ready && meds?.status !== "error" && <Working step={meds?.step} />}
      {ready && (
        <>
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
              {GROUPS.map((g) => {
                const count = changes.filter((m) => g.is.includes(m.action)).length, Icon = g.icon;
                return count > 0 && <span key={g.key} className={cn("flex items-center gap-2.5 text-2xl font-medium tracking-tight", g.text)}><Icon className="size-5" />{count} {g.short}</span>;
              })}
              {same.length > 0 && <span className="text-2xl font-medium tracking-tight text-muted-foreground">{same.length} the same</span>}
              {left.length > 1 && <Button variant="outline" size="sm" className="ml-auto" disabled={busy} onClick={all}>Yes to all</Button>}
            </div>
            {meds.missing.length > 0 && <p className="flex gap-3 rounded-2xl bg-observe-soft p-4"><TriangleAlert className="mt-0.5 size-5 shrink-0 text-observe" />We got no suggestion for {meds.missing.join(" or ")}. Most heart attacks need it.</p>}
          </div>
          {GROUPS.map((g) => {
            const mine = changes.filter((m) => g.is.includes(m.action));
            return mine.length > 0 && (
              <Part key={g.key} title={<span className={g.text}>{g.title}</span>}>
                <Head />
                <div className={cn("divide-y divide-white/[0.07] overflow-hidden rounded-3xl border", g.tint, g.edge)}>{mine.map((m, i) => row(m, i))}</div>
              </Part>
            );
          })}
          {same.length > 0 && <Part title="Staying the same"><div className="divide-y overflow-hidden rounded-3xl border">{same.map((m, i) => row(m, i + changes.length, true))}</div></Part>}
          <Handover value={note} onChange={setText} />
        </>
      )}
    </Screen>
  );
}
