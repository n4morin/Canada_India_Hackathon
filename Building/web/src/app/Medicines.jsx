import { cn } from "cn";
import { ChevronDown } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Part } from "./Stepper";

// Four groups, in the order a doctor acts on them. Each group has its own colour.
const GROUPS = [
  { key: "give", title: "Give now", dot: "bg-foreground" },
  { key: "stop", title: "Hold or stop", dot: "bg-observe" },
  { key: "keep", title: "Keep taking", dot: "bg-clear" },
  { key: "unknown", title: "Can't tell yet", dot: "bg-white/30" },
];

function groupOf(action) {
  if (action === "Give") return "give";
  if (action === "Continue") return "keep";
  if (action === "Cannot assess") return "unknown";
  return "stop"; // Pause, Avoid, Hold off, Hold off until PCI
}

// The first time takes about 25 seconds (guideline check), so keep each patient's answer for this visit.
const saved = new Map();

// One line per medicine. Clicking it shows the full sentence, the reasons and the guideline quote.
function Row({ item, open, toggle }) {
  const group = groupOf(item.action);
  const source = item.sources?.[0];
  // Only say the action when the group title doesn't already say it, e.g. "Pause" or "Until PCI".
  const note = group === "stop" ? item.action.replace("Hold off until PCI", "Until PCI") : null;
  return (
    <li>
      <button type="button" onClick={toggle} aria-expanded={open}
        className="flex w-full items-center gap-3 px-5 py-3.5 text-left transition-colors hover:bg-white/[0.04]">
        <span className="flex-1 font-medium">{item.medicine}</span>
        {note && <span className="text-sm text-observe">{note}</span>}
        <ChevronDown className={cn("size-4 shrink-0 text-muted-foreground transition-transform", open && "rotate-180")} />
      </button>
      {open && (
        <div className="space-y-2 px-5 pb-4 text-sm">
          <p>{item.suggestion}</p>
          {item.triggers?.length > 0 && <p className="text-muted-foreground">Because: {item.triggers.join(", ")}</p>}
          {item.evidence && (
            <p className="border-l-2 border-white/15 pl-3 text-muted-foreground">
              "{item.evidence}"{" "}
              {source && <a className="underline underline-offset-4 hover:text-foreground" href={source.url} target="_blank" rel="noreferrer">{source.org}, {source.year}</a>}
            </p>
          )}
        </div>
      )}
    </li>
  );
}

// Medicine suggestions for a suspected heart attack, shaped by this patient's kidneys, bleeding risk,
// diabetes and home medicines. The server drops any suggestion it could not back with a guideline sentence.
export default function Medicines({ caseId }) {
  const [result, setResult] = useState(saved.get(caseId) || null);
  const [error, setError] = useState(null);
  const [openId, setOpenId] = useState(null);

  useEffect(() => {
    if (saved.has(caseId)) { setResult(saved.get(caseId)); return; }
    let current = true;
    setResult(null); setError(null);
    api(`/cases/${caseId}/medications`, null, "POST")
      .then((r) => { saved.set(caseId, r); if (current) setResult(r); })
      .catch((e) => { if (current) setError(e.message); });
    return () => { current = false; };
  }, [caseId]);

  const items = result ? result.cards.flatMap((c) => [...c.items, ...c.more]) : [];
  const draft = <span className="rounded-full bg-observe-soft px-3 py-1 text-sm text-observe">{result?.label || "DRAFT – requires clinician approval"}</span>;

  return (
    <Part title="Medicines" aside={draft}>
      {error && <p className="text-act">Could not get medicine suggestions: {error}</p>}
      {!result && !error && <p className="text-muted-foreground">Checking the patient's medicines against the guidelines. The first time takes about half a minute.</p>}
      {result && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            {GROUPS.map((g) => {
              const inGroup = items.filter((i) => groupOf(i.action) === g.key);
              if (inGroup.length === 0) return null;
              return (
                <div key={g.key} className="space-y-2">
                  <h4 className="flex items-center gap-2 text-sm text-muted-foreground">
                    <span className={cn("size-2 rounded-full", g.dot)} />{g.title}
                  </h4>
                  <ul className="divide-y overflow-hidden rounded-2xl border">
                    {inGroup.map((item) => (
                      <Row key={item.id} item={item} open={openId === item.id} toggle={() => setOpenId(openId === item.id ? null : item.id)} />
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
          <p className="text-sm text-muted-foreground">
            Tap a medicine for the reason and the guideline. No doses or orders.
            {result.uncited.length > 0 && ` ${result.uncited.length} more left out: no guideline sentence backs them.`}
          </p>
        </div>
      )}
    </Part>
  );
}
