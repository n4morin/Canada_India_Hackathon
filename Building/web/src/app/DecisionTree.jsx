import { cn } from "cn";
import { ChevronRight } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { pct } from "@/lib/risk";
import Hover from "./Hover";

// Position (percent of width and height) and plain explanation of every node.
const NODES = {
  q1: { x: 30, y: 10, title: "Troponin above the limit?", check: 0, about: "A troponin above the sex-specific limit (16 ng/L in women, 34 ng/L in men) means the heart muscle is injured. Injury alone is not a heart attack." },
  q2: { x: 50, y: 37, title: "Is it changing?", check: 1, about: "A change of 20% or more between samples separates a new injury from a long-standing one, such as from kidney disease." },
  q3: { x: 70, y: 64, title: "Signs of poor blood flow?", check: 2, about: "Chest pain, other typical symptoms or ECG changes show the heart may not be getting enough blood." },
  no_injury: { x: 11, y: 37, title: "No heart injury", about: "Troponin is within the limit so far. A later sample can still rise, especially soon after symptoms start." },
  injury_stable: { x: 31, y: 64, title: "Long-standing injury", about: "Troponin is raised but steady, which fits a chronic cause rather than a new event." },
  injury_new: { x: 52, y: 90, title: "New injury, no flow signs", about: "The injury is new but nothing recorded points to blocked blood flow. Consider other acute causes." },
  fits_attack: { x: 87, y: 90, title: "Fits heart attack", about: "A new injury with signs of poor blood flow meets the Fourth Universal Definition of Myocardial Infarction." },
};
const EDGES = [["q1", "no_injury", "No"], ["q1", "q2", "Yes"], ["q2", "injury_stable", "No"], ["q2", "q3", "Yes"], ["q3", "injury_new", "No"], ["q3", "fits_attack", "Yes"]];
const PATHS = {
  no_troponin: ["q1"], no_injury: ["q1", "no_injury"], injury_unclear: ["q1", "q2"], injury_stable: ["q1", "q2", "injury_stable"],
  injury_new: ["q1", "q2", "q3", "injury_new"], fits_attack: ["q1", "q2", "q3", "fits_attack"],
};

function Node({ id, node, ioa, on, current }) {
  const check = node.check === undefined ? null : ioa.checks[node.check];
  const text = check && (check.reached ? check.answer : "not reached");
  const answer = text && text[0].toUpperCase() + text.slice(1);
  return (
    <Hover trigger={
      <button data-node={id} aria-current={current} style={{ left: `${node.x}%`, top: `${node.y}%` }}
        className={cn("absolute w-[19%] -translate-x-1/2 -translate-y-1/2 rounded-lg border-2 px-2 py-1.5 text-center text-sm leading-tight transition-all hover:z-10 hover:scale-110 hover:shadow-lg",
          current ? "border-primary bg-primary text-primary-foreground" : on ? "border-primary bg-card shadow-sm" : "border-dashed bg-card text-muted-foreground")}>
        <span className="font-semibold">{node.title}</span>
        {check && <span className="block">{answer}</span>}
      </button>}>
      <p className="font-semibold">{node.title}</p>
      <p className="mt-1 text-sm">{node.about}</p>
      <p className="mt-2 border-t pt-2 text-sm">
        {check ? <>This patient: <b>{answer}</b>. {check.detail}.</> : on ? "This patient's path ends here." : "This patient did not reach this outcome."}
      </p>
    </Hover>
  );
}

export default function DecisionTree({ view }) {
  const ioa = view.injury_or_attack;
  const path = PATHS[ioa.stage];
  const onEdge = (a, b) => path.includes(a) && path.includes(b);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">How it reached the decision</CardTitle>
        <CardDescription className="text-foreground">{ioa.summary} <span className="text-muted-foreground">Hover or tap any node for the explanation.</span></CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="relative h-80">
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 h-full w-full" aria-hidden="true">
            {EDGES.map(([a, b]) => (
              <line key={a + b} x1={NODES[a].x} y1={NODES[a].y} x2={NODES[b].x} y2={NODES[b].y} vectorEffect="non-scaling-stroke"
                stroke={onEdge(a, b) ? "var(--primary)" : "var(--input)"} strokeWidth={onEdge(a, b) ? 5 : 1.5} />
            ))}
          </svg>
          {EDGES.map(([a, b, label]) => (
            <span key={a + b} className="absolute -translate-x-1/2 -translate-y-1/2 rounded bg-card px-1 text-xs font-semibold" style={{ left: `${(NODES[a].x + NODES[b].x) / 2}%`, top: `${(NODES[a].y + NODES[b].y) / 2}%` }}>{label}</span>
          ))}
          {Object.entries(NODES).map(([id, node]) => (
            <Node key={id} id={id} node={node} ioa={ioa} on={path.includes(id)} current={path.at(-1) === id} />
          ))}
        </div>
        <div className="border-t pt-3">
          <h3 className="mb-2 text-sm font-semibold">How the model's risk built up</h3>
          <div className="flex flex-wrap items-center gap-1">
            {view.build_up.map((b, i) => (
              <span key={b.step + i} className="flex items-center gap-1">
                {i > 0 && <ChevronRight className="size-4 text-muted-foreground" />}
                <Hover trigger={
                  <button className="rounded-lg border bg-card px-3 py-1.5 text-left text-sm transition-all hover:border-primary hover:shadow-md">
                    <span className="block text-muted-foreground">{b.step}</span><b className="text-base tabular-nums">{pct(b.probability)}</b>
                  </button>}>
                  <p className="font-semibold">{b.step}</p>
                  {b.detail && <p className="text-sm">{b.detail}</p>}
                  <p className="mt-2 text-sm">{b.change === null ? `Starting point: ${pct(b.probability)}.` : `Adding this moved the risk ${b.change >= 0 ? "up" : "down"} by ${(Math.abs(b.change) * 100).toFixed(1)} points, to ${pct(b.probability)}.`}</p>
                </Hover>
              </span>
            ))}
          </div>
          <p className="mt-2 text-xs text-muted-foreground">The tree is a rule-based checklist. The risk figure comes from the trained model, which is not a tree.</p>
        </div>
      </CardContent>
    </Card>
  );
}
