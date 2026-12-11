import { HeartPulse, Menu } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { num, pct, shownTier, TierBadge, troponins } from "@/lib/risk";
import Assess from "./Assess";
import Check from "./Check";
import Decide from "./Decide";
import Details from "./Details";
import Home, { Reading } from "./Home";
import Intake from "./Intake";
import { Count } from "./motion";
import Record from "./Record";
import { LearningReport, OverrideLog } from "./Records";
import Retest from "./Retest";
import Sidebar from "./Sidebar";
import Stepper, { STEPS } from "./Stepper";
import Treat from "./Treat";

const HOME = { kind: "home" };
const READ_TIME = 1000; // show the note being read for at least this long

// One place at a time: home, a record being read, a patient, the form, or the override log.
export default function App() {
  const [setup, setSetup] = useState(null);
  const [rows, setRows] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [place, setPlace] = useState(HOME);
  const [data, setData] = useState(null); // {c, highlights, review, explanation}
  const [checkDocs, setCheckDocs] = useState(null); // the check stage's parsed files
  const [screen, setScreen] = useState("record");
  const [details, setDetails] = useState(false);
  const [menu, setMenu] = useState(false);
  const [log, setLog] = useState([]);
  const [notices, setNotices] = useState([]);
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const here = useRef(HOME);
  const version = useRef("");
  const seen = useRef(null);
  const began = useRef(0);
  const events = useRef(null);

  const go = useCallback((to) => { here.current = to; setPlace(to); setMenu(false); setDetails(false); window.scrollTo({ top: 0, behavior: "instant" }); }, []);
  const say = useCallback((text, caseId) => {
    const id = Math.random();
    setNotices((old) => [...old.filter((n) => n.text !== text), { id, text, caseId }].slice(-3));
    setTimeout(() => setNotices((old) => old.filter((n) => n.id !== id)), 8000);
  }, []);

  const load = useCallback(async (caseId) => {
    const [c, highlights, review, explanation] = await Promise.all([api(`/cases/${caseId}`), api(`/cases/${caseId}/highlights`), api(`/cases/${caseId}/review`), api(`/cases/${caseId}/explain`)]);
    if (here.current.id === caseId) setData({ c, highlights, review, explanation }); // ignore a late reply for another patient
  }, []);

  const tick = useCallback(async (force) => {
    const [board, inbox] = await Promise.all([api("/board"), api("/inbox")]);
    setRows(board); setJobs(inbox);
    const at = here.current;
    const row = at.kind === "case" && board.find((r) => r.id === at.id);
    if (at.kind === "case" && !row) go(HOME);
    if (row && (force || row.version !== version.current)) { version.current = row.version; await load(row.id); }
    if (!seen.current) seen.current = new Map(inbox.map((j) => [j.id, j.status]));
    for (const j of inbox) {
      const was = seen.current.get(j.id);
      seen.current.set(j.id, j.status);
      if (j.status !== was && j.status !== "reading") events.current?.(j, board);
    }
    return board;
  }, [go, load]);

  const open = useCallback(async (caseId, to) => {
    version.current = ""; setData(null);
    go({ kind: "case", id: caseId });
    try {
      const board = await tick(true);
      const step = board.find((r) => r.id === caseId)?.step;
      const c = board.find((r) => r.id === caseId);
      setScreen(to || (step === "done" ? (c?.plan === "treat" ? "treat" : "decide") : step) || "record");
    } catch (e) { say(e.message); }
  }, [go, say, tick]);

  // Something in the inbox has finished.
  events.current = (j, board) => {
    const at = here.current;
    const name = j.label || "The new patient";
    if (j.status === "error") { if (at.kind === "job" && at.id === j.id) return; return say(`${j.label || j.source}: ${j.error}`); }
    if (at.kind === "job" && at.id === j.id) return setTimeout(() => here.current.id === j.id && open(j.case_id), Math.max(0, READ_TIME - (Date.now() - began.current)));
    if (j.kind === "result" && at.id === j.case_id) { setScreen("retest"); return window.scrollTo({ top: 0, behavior: "instant" }); }
    say(j.kind === "result" ? `New result for ${name}.` : `${name}'s record is ready.`, board.some((r) => r.id === j.case_id) ? j.case_id : undefined);
  };

  const run = useCallback(async (work) => {
    setBusy(true);
    try { await work(); await tick(true); return true; } catch (e) { say(e.message); return false; } finally { setBusy(false); }
  }, [say, tick]);

  // Records go into the inbox. We follow the first one while it's read.
  const send = useCallback((path, body) => run(async () => {
    began.current = Date.now();
    const got = [await api(path, body, "POST")].flat();
    const first = got.find((j) => j.kind === "record" && j.status === "reading");
    const bad = got.find((j) => j.status === "error");
    if (first) { got.forEach((j) => seen.current?.set(j.id, "reading")); setJobs((old) => [...old, ...got]); go({ kind: "job", id: first.id }); }
    else if (bad) say(`${bad.source}: ${bad.error}`);
  }), [go, run, say]);
  // Scanned files go to the check stage: parsed and their medications checked against RxNorm,
  // but nothing is read until the doctor has corrected any typos and continued.
  const checkFiles = useCallback(async (form) => {
    let docs = null;
    await run(async () => { docs = await api("/check", form, "POST"); });
    if (docs?.length) { setCheckDocs(docs); go({ kind: "check" }); }
  }, [go, run]);

  // So do pasted text and the example note: the check stage sits between every entry and the reading.
  const checkText = useCallback(async (text) => {
    let docs = null;
    await run(async () => { docs = await api("/check/texts", { items: [{ name: "Pasted text", text }] }, "POST"); });
    if (docs?.length) { setCheckDocs(docs); go({ kind: "check" }); }
  }, [go, run]);

  const checkExample = useCallback(async (which) => {
    let docs = null;
    await run(async () => { docs = await api(`/check/example/${which}`, null, "POST"); });
    if (docs?.length) { setCheckDocs(docs); go({ kind: "check" }); }
  }, [go, run]);

  useEffect(() => {
    Promise.all([api("/ui/options"), api("/model/info"), api("/guidelines"), tick()])
      .then(([options, info, guidelines]) => setSetup({ options, info, guidelines })).catch((e) => say(e.message));
  }, [say, tick]);

  const c = place.kind === "case" ? data?.c : null;
  const working = jobs.some((j) => j.status === "reading") || c?.fit?.status === "loading" || c?.meds?.status === "loading";
  useEffect(() => {
    let lost = false;
    const t = setInterval(() => tick().then(() => { lost = false; }, () => { if (!lost) say("Lost contact with the server."); lost = true; }), working ? 400 : 1500);
    return () => clearInterval(t);
  }, [working, tick, say]);
  useEffect(() => { if (place.kind === "log") api("/overrides").then(setLog); }, [place, rows]);

  // Get the medicines ready in the background, so they're waiting by the time they're needed.
  const likely = c && c.checked && !c.outcome && (troponins(c.record).length > 1 || screen === "decide") && shownTier(c.risk.tier, troponins(c.record).length > 0) === "act" ? `${c.id}:${c.risk_history.length}` : "";
  useEffect(() => { if (likely) api(`/cases/${likely.split(":")[0]}/medicines`, null, "POST").catch(() => {}); }, [likely]);

  // Files can be dropped anywhere. They go through the check stage like any other scan.
  useEffect(() => {
    const has = (e) => e.dataTransfer?.types?.includes("Files");
    const onOver = (e) => { if (has(e)) { e.preventDefault(); setOver(true); } };
    const onLeave = (e) => { if (!e.relatedTarget) setOver(false); };
    const onDrop = (e) => {
      if (!has(e)) return;
      e.preventDefault();
      setOver(false);
      const form = new FormData();
      [...e.dataTransfer.files].forEach((f) => form.append("files", f));
      checkFiles(form);
    };
    window.addEventListener("dragover", onOver); window.addEventListener("dragleave", onLeave); window.addEventListener("drop", onDrop);
    return () => { window.removeEventListener("dragover", onOver); window.removeEventListener("dragleave", onLeave); window.removeEventListener("drop", onDrop); };
  }, [checkFiles]);

  if (!setup) return <p className="p-6 text-muted-foreground">{notices.at(-1)?.text || "Starting."}</p>;

  const row = c && rows.find((r) => r.id === c.id);
  const broken = c?.watches.filter((w) => ["broken", "overdue"].includes(w.status) && !w.decision && w.at_stake?.matters) || [];
  const job = place.kind === "job" && jobs.find((j) => j.id === place.id);
  const next = rows.find((r) => r.id !== place.id && (["record", "assess", "decide", "treat"].includes(r.step) || (r.step === "retest" && r.unresolved)));
  const goTo = (step) => { setScreen(step); window.scrollTo({ top: 0, behavior: "instant" }); };
  const tier = c && shownTier(c.risk.tier, troponins(c.record).length > 0);
  const shared = { c, run, busy, broken, setup, goTo };

  const fixRecord = () => go({ kind: "form", fix: { id: c.id, label: c.label, note: c.note, record: c.record, evidence: c.evidence, problems: c.problems, spans: data.highlights } });
  const formDone = (from) => async (id) => {
    if (from) await api(`/cases/${from}`, null, "DELETE").catch(() => {});
    await open(id);
  };

  return (
    <div className="flex min-h-screen">
      <Sidebar rows={rows} jobs={jobs} place={place} go={go} open={open} show={menu} close={() => setMenu(false)}
        dismiss={(id) => run(() => api(`/inbox/${id}`, null, "DELETE"))} />

      <div className="flex min-w-0 flex-1 flex-col">
        {c ? (
          <header className="sticky top-0 z-20 border-b bg-background">
            <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4 sm:px-8">
              <Button variant="ghost" size="icon" className="-ml-2 lg:hidden" aria-label="Patients" onClick={() => setMenu(true)}><Menu /></Button>
              <div className="min-w-0 flex-1">
                <h1 className="truncate text-xl font-medium tracking-tight">{c.label}</h1>
                <p className="truncate text-sm text-muted-foreground">{[`${num(c.record.age)}, ${c.record.sex === "M" ? "male" : "female"}`, ...c.record.admission_reasons].join(" · ")}</p>
              </div>
              <button className="flex items-center gap-3 rounded-full py-1 pr-1 pl-4 transition-colors hover:bg-white/5" onClick={() => setDetails(true)}>
                <span data-testid="header-risk" className="text-2xl font-semibold tracking-tight"><Count value={c.risk.probability} format={pct} /></span>
                <TierBadge tier={tier} className="max-sm:hidden" />
                <span className="rounded-full bg-white/10 px-3 py-1.5 text-sm max-sm:hidden">Why?</span>
              </button>
            </div>
            <Stepper at={screen} reached={row?.step || "record"} go={goTo} />
          </header>
        ) : (
          <div className="p-4 lg:hidden"><Button variant="ghost" size="icon" aria-label="Patients" onClick={() => setMenu(true)}><Menu /></Button></div>
        )}

        {/* No fade-out: the last patient's buttons must be gone the moment another is opened. */}
          <motion.main key={place.kind + (place.id || "") + (c ? screen : "")} className="flex flex-1 flex-col"
            initial={{ opacity: 0, x: 14 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.12 }}>
            {place.kind === "home" && <Home busy={busy} check={checkFiles} checkText={checkText} checkExample={checkExample} byHand={() => go({ kind: "form" })} hasPatients={rows.length > 0} />}
            {place.kind === "job" && <Reading job={job} byHand={(text) => go({ kind: "form", fix: { note: text } })} />}
            {place.kind === "check" && checkDocs && <Check docs={checkDocs} send={send} busy={busy} byHand={() => go({ kind: "form" })} />}
            {place.kind === "form" && <div className="mx-auto w-full max-w-6xl p-5 sm:p-8"><Intake options={setup.options} llm={setup.options.llm_key} run={run} done={formDone(place.fix?.id)} start={place.fix} /></div>}
            {place.kind === "log" && <div className="mx-auto w-full max-w-5xl space-y-5 p-5 sm:p-8"><OverrideLog log={log} /><LearningReport log={log} llm={setup.options.llm_key} run={run} /></div>}
            {place.kind === "case" && !c && <p className="p-8 text-muted-foreground">Opening.</p>}
            {c && screen === "record" && <Record {...shared} highlights={data.highlights} review={data.review} fix={fixRecord} />}
            {c && screen === "assess" && <Assess {...shared} explanation={data.explanation} />}
            {c && screen === "retest" && <Retest {...shared} send={send} />}
            {c && screen === "decide" && <Decide {...shared} next={next} open={open} home={() => go(HOME)} />}
            {c && screen === "treat" && <Treat {...shared} next={next} open={open} home={() => go(HOME)} />}
          </motion.main>
      </div>

      {c && <Details show={details} close={() => setDetails(false)} c={c} explanation={data.explanation} setup={setup} run={run} />}

      <div className="fixed right-5 bottom-24 z-50 flex w-80 flex-col gap-2" aria-live="polite">
        <AnimatePresence>
          {notices.map((n) => (
            <motion.div key={n.id} layout initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.15 }}
              className="flex items-center gap-3 rounded-2xl border border-white/10 bg-popover p-4 text-sm shadow-lg">
              <span className="flex-1">{n.text}</span>
              {n.caseId && <Button size="sm" onClick={() => { setNotices((o) => o.filter((x) => x.id !== n.id)); open(n.caseId); }}>Open</Button>}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>

      {over && <div className="pointer-events-none fixed inset-0 z-50 grid place-items-center bg-background/90 text-3xl font-medium tracking-tight"><span className="flex items-center gap-4"><HeartPulse className="size-8" />Drop to add</span></div>}
    </div>
  );
}

export { STEPS };
