import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";
import { pct, TIERS } from "@/lib/risk";

export function OverrideLog({ log }) {
  const rows = log.filter((e) => e.kind === "override").reverse();
  return (
    <Card>
      <CardHeader><CardTitle className="text-xl">Override log</CardTitle></CardHeader>
      <CardContent>
        {rows.length ? (
          <Table>
            <TableHeader><TableRow>{["Time", "Patient", "Model", "Clinician", "Reason", "By"].map((h) => <TableHead key={h}>{h}</TableHead>)}</TableRow></TableHeader>
            <TableBody>
              {rows.map((e, i) => (
                <TableRow key={i}>
                  {[new Date(e.at).toLocaleTimeString(), e.case, `${TIERS[e.model_tier].label} ${pct(e.probability)}`, TIERS[e.tier].label, e.reason, e.author].map((v, j) => <TableCell key={j} className="whitespace-normal">{v}</TableCell>)}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : <p>No overrides yet.</p>}
      </CardContent>
    </Card>
  );
}

export function LearningReport({ log, llm, run }) {
  const [report, setReport] = useState(null);
  const decided = new Map(log.filter((e) => e.kind === "proposal").map((e) => [e.title, e.decision]));
  return (
    <Card>
      <CardHeader><CardTitle className="text-xl">Learning report</CardTitle><CardDescription>Summarises override reasons. Nothing retrains automatically.</CardDescription></CardHeader>
      <CardContent className="space-y-3">
        <Button disabled={!llm} onClick={() => run(async () => setReport(await api("/learning-report", null, "POST")))}>Summarise overrides</Button>
        {report && <p>{report.summary}</p>}
        {report?.proposals.map((p) => (
          <div key={p.title} className="rounded-lg border p-3">
            <b>{p.title}</b><p className="text-sm">{p.why}</p>
            {decided.has(p.title) ? <p className="mt-2 text-sm font-semibold">Decision: {decided.get(p.title)}</p> : (
              <div className="mt-2 flex gap-2">
                {["approved", "rejected"].map((d) => (
                  <Button key={d} variant="outline" size="sm" onClick={() => run(() => api("/learning-report/decision", { title: p.title, decision: d }))}>{d === "approved" ? "Approve" : "Reject"}</Button>
                ))}
              </div>
            )}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
