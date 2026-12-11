import { useCallback, useEffect, useRef, useState } from "react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { num, shownTier, troponins } from "@/lib/risk";
import Contributions from "./Contributions";
import DecisionTree from "./DecisionTree";
import Intake from "./Intake";
import PatientColumns from "./PatientColumns";
import { LearningReport, OverrideLog } from "./Records";
import RiskCard from "./RiskCard";
import Workbench from "./Workbench";

// Rule-in first, then anything unresolved, then by risk.
const order = (rows) => [...rows].sort((a, b) =>
  (shownTier(b.tier, b.has_troponin) === "act") - (shownTier(a.tier, a.has_troponin) === "act")
  || (b.unresolved > 0) - (a.unresolved > 0) || b.probability - a.probability);

export default function App() {
  const [setup, setSetup] = useState(null);
  const [view, setView] = useState("patient");
  const [rows, setRows] = useState([]);
  const [id, setId] = useState(null);
  const [data, setData] = useState(null); // {c, highlights, explanation}
  const [whatif, setWhatif] = useState(null);
  const [log, setLog] = useState([]);
  const [llm, setLlm] = useState(true);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const current = useRef(null);
  const version = useRef("");
  const whatifSeq = useRef(0);
  const timer = useRef(null);

  const load = useCallback(async (caseId) => {
    const [c, highlights, explanation] = await Promise.all([api(`/cases/${caseId}`), api(`/cases/${caseId}/highlights`), api(`/cases/${caseId}/explain`)]);
    if (current.current === caseId) setData({ c, highlights, explanation }); // ignore a late reply for another patient
  }, []);

  const open = useCallback(async (caseId) => {
    current.current = caseId;
    whatifSeq.current++;
    setId(caseId); setWhatif(null); setView("patient"); setData(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
    await load(caseId).catch((e) => setError(e.message));
  }, [load]);

  const refresh = useCallback(async (force) => {
    const [board, entries] = await Promise.all([api("/board"), api("/overrides")]);
    setRows(board); setLog(entries);
    const row = board.find((r) => r.id === current.current);
    if (current.current && !row) { current.current = null; setId(null); setData(null); }
    else if (row && (force || row.version !== version.current)) await load(row.id);
    version.current = row?.version ?? "";
    return board;
  }, [load]);

  const run = useCallback(async (work) => {
    setError("");
    try { await work(); await refresh(true); } catch (e) { setError(e.message); }
  }, [refresh]);

  useEffect(() => {
    Promise.all([api("/ui/options"), api("/model/info"), api("/guidelines"), refresh(false)])
      .then(([options, info, guidelines, board]) => {
        setSetup({ options, info, guidelines });
        if (board.length && !current.current) open(order(board)[0].id);
      })
      .catch((e) => setError(e.message));
    const poll = setInterval(() => refresh(false).catch(() => setError("Lost contact with the server.")), 4000);
    return () => clearInterval(poll);
  }, [refresh, open]);

  const shown = order(rows).filter((r) => r.label.toLowerCase().includes(search.trim().toLowerCase()));

  useEffect(() => {
    const onKey = (e) => {
      const typing = e.target.closest?.('input, textarea, [role="slider"], [role="combobox"], [role="listbox"], [role="tablist"]');
      if (e.key === "Escape") { setSearch(""); document.activeElement?.blur(); setWhatif(null); setView("patient"); }
      else if (typing) { if (e.target.id === "search" && e.key === "Enter" && shown[0]) open(shown[0].id); }
      else if (e.key === "/") { e.preventDefault(); setView("patient"); document.getElementById("search")?.focus(); }
      else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (!shown.length) return;
        const at = shown.findIndex((r) => r.id === id);
        open(shown[at < 0 ? 0 : Math.min(shown.length - 1, Math.max(0, at + (e.key === "ArrowDown" ? 1 : -1)))].id);
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  });

  const runWhatif = (apply) => {
    clearTimeout(timer.current);
    const seq = ++whatifSeq.current;
    if (!apply) return setWhatif(null);
    const base = whatif || { record: data.c.record, risk: data.c.risk, injury_or_attack: data.c.injury_or_attack, build_up: data.c.build_up, explanation: data.explanation };
    const record = structuredClone(base.record);
    apply(record);
    setWhatif({ ...base, record });
    timer.current = setTimeout(async () => {
      try {
        const [out, explanation] = await Promise.all([api("/predict", record), api("/explain", record)]);
        if (seq === whatifSeq.current) setWhatif({ record, risk: out, injury_or_attack: out.injury_or_attack, build_up: out.build_up, explanation });
      } catch (e) { setError(e.message); }
    }, 250);
  };

  if (!setup) return <p className="p-6">{error || "Starting."}</p>;

  const c = data?.c;
  const shownView = whatif || (c && { record: c.record, risk: c.risk, injury_or_attack: c.injury_or_attack, build_up: c.build_up, explanation: data.explanation });
  const broken = c?.watches.filter((w) => ["broken", "overdue"].includes(w.status) && !w.decision && w.at_stake?.matters) || [];
  const trop = c && troponins(c.record).at(-1);

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 flex flex-wrap items-center gap-4 border-b bg-card px-5 py-2.5">
        <h1 className="text-lg font-bold">ED heart attack risk</h1>
        <Tabs value={view} onValueChange={setView}>
          <TabsList><TabsTrigger value="patient">Patients</TabsTrigger><TabsTrigger value="log">Override log</TabsTrigger><TabsTrigger value="report">Learning report</TabsTrigger></TabsList>
        </Tabs>
        {view === "patient" && c && (
          <p className="text-sm"><b className="text-base">{c.label}</b>, {num(c.record.age)} {c.record.sex}. {c.record.comorbidities.join(", ") || "No conditions recorded"}. {trop ? `Troponin ${num(trop.value)} ng/L at ${num(trop.hours)} h` : "No troponin"}</p>
        )}
        <div className="ml-auto flex items-center gap-4">
          <Label className="flex items-center gap-2"><Switch checked={llm} onCheckedChange={setLlm} />Note reading (Cohere)</Label>
          <Button onClick={() => setView("new")}>New patient</Button>
        </div>
      </header>

      <main className="mx-auto max-w-[1880px] space-y-4 p-4">
        {error && (
          <Alert className="border-foreground">
            <AlertDescription className="flex items-center justify-between gap-4">{error}<Button size="sm" variant="outline" onClick={() => setError("")}>Dismiss</Button></AlertDescription>
          </Alert>
        )}

        {view === "new" && <Intake options={setup.options} llm={llm} run={run} done={open} />}
        {view === "log" && <OverrideLog log={log} />}
        {view === "report" && <LearningReport log={log} llm={llm} run={run} />}

        {view === "patient" && (
          <>
            {broken.length > 0 && !whatif && (
              <Alert className="border-2 border-foreground" data-testid="broken">
                <AlertTitle className="text-lg">What was written no longer holds</AlertTitle>
                <AlertDescription className="text-foreground">
                  {[...new Set(broken.map((w) => w.fact))].map((f) => <p key={f} className="font-semibold">{f}</p>)}
                  {broken.map((w) => (
                    <div key={w.id} className="mt-1 flex flex-wrap items-center gap-2">
                      <span>{w.author} at {num(w.hours)} h: "{w.quote}"</span>
                      {["stand_by", "revise"].map((d) => <Button key={d} size="sm" variant="outline" onClick={() => run(() => api(`/cases/${c.id}/watches/${w.id}/decision`, { decision: d }))}>{d === "revise" ? "I will revise" : "Stand by it"}</Button>)}
                    </div>
                  ))}
                </AlertDescription>
              </Alert>
            )}
            {c ? (
              <div key={c.id} className="space-y-4">
                <div className="grid items-start gap-4 xl:grid-cols-[26rem_1fr]">
                  <RiskCard c={c} view={shownView} whatif={!!whatif} guidelines={setup.guidelines} run={run} />
                  <DecisionTree view={shownView} />
                </div>
                <div className="grid items-start gap-4 xl:grid-cols-2">
                  <Contributions explanation={shownView.explanation} />
                  <Workbench c={c} view={shownView} whatif={whatif} highlights={data.highlights} info={setup.info} units={setup.options.units} llm={llm} run={run} runWhatif={runWhatif} />
                </div>
              </div>
            ) : (
              <div className="flex items-center gap-3 rounded-lg border bg-card p-6">
                <span>{id ? "Loading patient." : rows.length ? "Choose a patient below." : "No patients yet."}</span>
                {!rows.length && <Button variant="outline" onClick={() => run(async () => open((await api("/examples/arrival", null, "POST")).id))}>Load example patient</Button>}
              </div>
            )}
            <PatientColumns rows={shown} selected={id} search={search} setSearch={setSearch} open={open} />
          </>
        )}
      </main>
    </div>
  );
}
