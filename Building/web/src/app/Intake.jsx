import { cn } from "cn";
import { Camera, FileText, LoaderCircle } from "lucide-react";
import { useRef, useState } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import Marked from "./Marked";
import Pick from "./Pick";

const FLAGS = { chest_text: "Chest pain", sob_text: "Breathlessness", sweat_text: "Sweating", pain_radiating: "Pain spreads", exertional: "Chest pain on exertion", own_cad_history: "Own coronary disease", dyslipidemia: "High cholesterol", family_history: "Family history" };
const LABS = ["troponin", "troponin", "creatinine", "glucose", "urea", "wbc", "haemoglobin", "potassium", "sodium"];
const VITALS = ["hr", "sbp", "dbp", "respiratory_rate", "temperature"];
const ECG = { st_segment: ["Normal", "Elevation", "Depression"], t_wave: ["Normal", "Inverted", "Peaked", "Nonspecific abnormality"], q_wave: ["Normal", "Pathological"], affected_region: ["Anterior", "Inferior", "Lateral", "Diffuse"] };

// The form keeps strings so that "not given" stays different from zero.
function toForm(record) {
  const rows = (names, list, key) => {
    const left = [...(list || [])].sort((a, b) => a.hours - b.hours);
    const out = names.map((name, i) => {
      const at = left.findIndex((x) => x[key] === name);
      const found = at < 0 ? null : left.splice(at, 1)[0];
      return { name, value: found ? String(found.value) : "", hours: String(found ? found.hours : name === "troponin" && i === 1 ? 3 : 0) };
    });
    return out.concat(left.map((x) => ({ name: x[key], value: String(x.value), hours: String(x.hours) })));
  };
  return {
    age: record ? String(record.age) : "", sex: record?.sex || "",
    reasons: [record?.admission_reasons?.[0] || "", record?.admission_reasons?.[1] || ""],
    conditions: record?.comorbidities || [], flags: { ...(record?.flags || {}) },
    labs: rows(LABS, record?.labs, "test"), vitals: rows(VITALS, record?.vitals, "type"), ecg: { ...(record?.ecg || {}) },
  };
}

function toPatient(f) {
  const filled = (rows, key) => rows.filter((r) => r.value !== "").map((r) => ({ [key]: r.name, value: Number(r.value), hours: Number(r.hours) || 0 }));
  const ecg = Object.fromEntries(Object.entries(f.ecg).filter(([, v]) => v));
  return {
    age: Number(f.age), sex: f.sex, admission_reasons: [...new Set(f.reasons.filter(Boolean))], comorbidities: f.conditions,
    flags: f.flags, labs: filled(f.labs, "test"), vitals: filled(f.vitals, "type"), ecg: Object.keys(ecg).length ? ecg : null,
  };
}

export default function Intake({ options, llm, run, done, start }) {
  const [label, setLabel] = useState(start?.label || "");
  const [note, setNote] = useState(start?.note || "");
  const [files, setFiles] = useState([]);
  const [read, setRead] = useState(start?.record ? { evidence: start.evidence || [], problems: start.problems || [], spans: start.spans || [] } : null);
  const [form, setForm] = useState(() => toForm(start?.record || null));
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [scanning, setScanning] = useState(false);
  const docs = useRef(null);
  const photos = useRef(null);

  const change = (apply) => setForm((old) => { const next = structuredClone(old); apply(next); return next; });
  const missing = (value) => read && !value && <Badge variant="outline" className="mt-1 text-muted-foreground">not in document</Badge>;

  // Picking files only lists them; nothing is sent until "Scan files".
  const addFiles = (list) => {
    const picked = [...list]; // copy now: the file input is cleared right after
    if (!picked.length) return;
    setFiles((old) => [...old, ...picked.map((f) => (
      { id: crypto.randomUUID(), name: f.name, file: f, status: "added", error: null, text: "", preview: f.type.startsWith("image/") ? URL.createObjectURL(f) : null }))]);
  };
  const choose = (e) => { addFiles(e.target.files); e.target.value = ""; };

  // Read every file that has been added but not yet scanned, in one request.
  const scan = async () => {
    const queued = files.filter((f) => f.status === "added");
    if (!queued.length) return;
    const ids = queued.map((f) => f.id); // rows are replaced by setFiles, so match by id
    setScanning(true);
    setFiles((old) => old.map((f) => (ids.includes(f.id) ? { ...f, status: "reading" } : f)));
    await run(async () => {
      const data = new FormData();
      queued.forEach((f) => data.append("files", f.file));
      const results = await api("/documents/text", data);
      setFiles((old) => old.map((f) => {
        const at = ids.indexOf(f.id);
        return at < 0 ? f : { ...f, status: results[at].status, error: results[at].error, text: results[at].text };
      }));
      const text = results.filter((r) => r.status === "ok").map((r) => r.text);
      if (text.length) {
        setNote((old) => [old, ...text].filter(Boolean).join("\n\n"));
        setRead(null); // the note changed, so an earlier read no longer matches it
      }
    });
    setScanning(false);
  };

  const readNote = async () => {
    setBusy(true);
    await run(async () => { const got = await api("/read_note", { note }); setRead(got); setForm(toForm(got.record)); });
    setBusy(false);
  };

  const score = () => run(async () => {
    const view = await api("/cases/confirmed", { label: label.trim() || "New patient", patient: toPatient(form), note: note.trim() || null, evidence: read?.evidence || [], read_by_llm: !!read && !!note.trim() });
    await done(view.id);
  });

  const measures = (key) => (
    <div className="grid grid-cols-2 gap-3 2xl:grid-cols-3">
      {form[key].map((row, i) => (
        <div key={i} className="space-y-1">
          <Label>{row.name} ({options.units[row.name]})</Label>
          <div className="flex items-center gap-1.5">
            <Input type="number" aria-label={`${row.name} value ${i + 1}`} value={row.value} onChange={(e) => change((f) => { f[key][i].value = e.target.value; })} />
            <span className="text-sm whitespace-nowrap text-muted-foreground">at h</span>
            <Input type="number" className="w-20" aria-label={`${row.name} hours ${i + 1}`} value={row.hours} onChange={(e) => change((f) => { f[key][i].hours = e.target.value; })} />
          </div>
          {missing(row.value)}
        </div>
      ))}
    </div>
  );
  const check = (text, on, set) => <Label key={text} className="flex items-center gap-2 font-normal"><Checkbox checked={on} onCheckedChange={(v) => set(v === true)} />{text}</Label>;

  return (
    <div className="grid items-start gap-4 xl:grid-cols-2">
      <Card>
        <CardHeader><CardTitle>Add the admission note</CardTitle><CardDescription>PDF, photo, DOCX or TXT. Add the files, then press Scan. Use synthetic notes only.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          <div onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); addFiles(e.dataTransfer.files); }}
            className={cn("relative flex flex-col items-center gap-3 rounded-3xl border border-dashed border-white/25 p-8 transition-colors", over && "border-primary bg-accent")}>
            <p>Drop files here</p>
            <div className="flex gap-3">
              <Button variant="outline" onClick={() => docs.current.click()}><FileText />PDF or document</Button>
              <Button variant="outline" onClick={() => photos.current.click()}><Camera />Photo</Button>
            </div>
            <input ref={docs} data-testid="docs" type="file" multiple hidden accept=".pdf,.docx,.txt,.md" onChange={choose} />
            <input ref={photos} data-testid="photos" type="file" multiple hidden accept="image/png,image/jpeg,image/webp" capture="environment" onChange={choose} />
            {scanning && (
              <div className="absolute inset-0 z-10 flex items-center justify-center gap-3 rounded-3xl bg-background/75 backdrop-blur-sm" data-testid="scan-spinner">
                <LoaderCircle className="size-6 animate-spin" />Reading files…
              </div>
            )}
          </div>
          {files.length > 0 && (
            <div className="space-y-2">
              {files.map((f, i) => (
                <div key={i} className="flex items-center gap-3 rounded-2xl bg-white/[0.04] p-3 text-sm" data-testid="file-row">
                  {f.preview ? <img src={f.preview} alt={f.name} className="size-14 rounded object-cover" /> : <FileText className="size-6" />}
                  <div><b>{f.name}</b>
                    <p className="text-muted-foreground">
                      {f.status === "added" && "Added — not scanned yet"}
                      {f.status === "reading" && "Scanning…"}
                      {f.status === "ok" && "Text read"}
                      {f.status === "error" && f.error}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
          {files.some((f) => f.status === "added") && (
            <Button onClick={scan} disabled={scanning}>
              Scan {files.filter((f) => f.status === "added").length} file{files.filter((f) => f.status === "added").length === 1 ? "" : "s"}
            </Button>
          )}
          <Textarea aria-label="Note text" rows={12} className="max-h-96 min-h-64" placeholder="Or paste the note here" value={note} onChange={(e) => { setNote(e.target.value); setRead(null); }} />
          <div className="flex items-center gap-3">
            <Button disabled={!llm || busy || note.trim().length < 20} onClick={readNote}>{busy ? "Reading note..." : "Read note"}</Button>
            <span className="text-sm text-muted-foreground">{!llm ? "Reading needs a Cohere key. Type the values in." : options.llm_key ? "Cohere copies facts from the note. It does not estimate risk." : "No Cohere key in backend/.env."}</span>
          </div>
          {read && (
            <>
              <h3 className="font-semibold">Where the values came from</h3>
              <div className="max-h-80 overflow-auto"><Marked text={note} spans={read.spans.map((s) => ({ ...s, title: s.label, plain: true }))} /></div>
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Check the values, then score</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          {read?.problems.map((p) => <Alert key={p}><AlertDescription>{p}</AlertDescription></Alert>)}
          <div className="grid grid-cols-3 gap-3">
            <div className="space-y-1"><Label htmlFor="bed">Bed or label</Label><Input id="bed" value={label} onChange={(e) => setLabel(e.target.value)} /></div>
            <div className="space-y-1"><Label htmlFor="age">Age</Label><Input id="age" type="number" min={18} max={120} value={form.age} onChange={(e) => change((f) => { f.age = e.target.value; })} />{missing(form.age)}</div>
            <div><Pick label="Sex" value={form.sex} onChange={(v) => change((f) => { f.sex = v; })} options={["M", "F"]} />{missing(form.sex)}</div>
            {[0, 1].map((i) => <Pick key={i} label={i ? "Second reason" : "Main reason"} none="Not stated" value={form.reasons[i]} onChange={(v) => change((f) => { f.reasons[i] = v; })} options={options.reasons} />)}
          </div>
          <h3 className="font-semibold">Bloods</h3>
          {measures("labs")}
          <h3 className="font-semibold">ECG</h3>
          <div className="grid grid-cols-2 gap-3">
            {Object.entries(ECG).map(([key, values]) => (
              <div key={key}><Pick label={key.replace("_", " ")} none="Not stated" value={form.ecg[key] || ""} onChange={(v) => change((f) => { f.ecg[key] = v || null; })} options={values} />{missing(form.ecg[key])}</div>
            ))}
          </div>
          <h3 className="font-semibold">Vital signs</h3>
          {measures("vitals")}
          <h3 className="font-semibold">Symptoms and history</h3>
          <div className="grid grid-cols-2 gap-2 2xl:grid-cols-3">{Object.entries(FLAGS).map(([k, v]) => check(v, !!form.flags[k], (on) => change((f) => { f.flags[k] = on; })))}</div>
          <h3 className="font-semibold">Conditions</h3>
          <div className="grid grid-cols-2 gap-2">{options.conditions.map((c) => check(c, form.conditions.includes(c), (on) => change((f) => { f.conditions = on ? [...f.conditions, c] : f.conditions.filter((x) => x !== c); })))}</div>
          <Button size="lg" disabled={!form.age || !form.sex} onClick={score}>Confirm and score</Button>
        </CardContent>
      </Card>
    </div>
  );
}
