import { cn } from "cn";
import { motion } from "motion/react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
        className={cn("absolute w-[21%] -translate-x-1/2 -translate-y-1/2 rounded-2xl border px-2 py-2 text-center text-xs leading-tight transition-all duration-200 hover:z-10 hover:scale-105",
          current ? "border-(--tone) bg-[#2a2a2d]" : on ? "border-white/25 bg-[#232325]" : "border-white/[0.07] bg-[#1d1d1f] text-muted-foreground")}>
        <span className="font-medium">{node.title}</span>
        {check && <span className={cn("mt-0.5 block", on ? "text-foreground/70" : "")}>{answer}</span>}
      </button>}>
      <p className="font-semibold">{node.title}</p>
      <p className="mt-1 text-sm">{node.about}</p>
      <p className="mt-2 border-t pt-2 text-sm">
        {check ? <>This patient: <b>{answer}</b>. {check.detail}.</> : on ? "This patient's path ends here." : "This patient did not reach this outcome."}
      </p>
    </Hover>
  );
}

const TONE = { fits_attack: "act", injury_new: "observe", injury_unclear: "observe", injury_stable: "observe", no_injury: "clear" };

export default function DecisionTree({ view }) {
  const ioa = view.injury_or_attack;
  const path = PATHS[ioa.stage];
  const onEdge = (a, b) => path.includes(a) && path.includes(b);
  return (
    <Card className="border-0 bg-transparent p-0" style={{ "--tone": TONE[ioa.stage] ? `var(--${TONE[ioa.stage]})` : "var(--foreground)" }}>
      <CardHeader className="px-0">
        <CardTitle>Injury or heart attack?</CardTitle>
        <CardDescription>{ioa.summary}</CardDescription>
      </CardHeader>
      <CardContent className="px-0 space-y-4">
        <div className="relative h-72">
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 h-full w-full" aria-hidden="true">
            {EDGES.map(([a, b]) => <line key={a + b} x1={NODES[a].x} y1={NODES[a].y} x2={NODES[b].x} y2={NODES[b].y} vectorEffect="non-scaling-stroke" stroke="white" strokeOpacity={0.1} strokeWidth={1.5} />)}
            {EDGES.filter(([a, b]) => onEdge(a, b)).map(([a, b], i) => (
              <motion.line key={ioa.stage + a + b} x1={NODES[a].x} y1={NODES[a].y} vectorEffect="non-scaling-stroke" stroke="white" strokeOpacity={0.7} strokeWidth={2} strokeLinecap="round"
                initial={{ x2: NODES[a].x, y2: NODES[a].y }} animate={{ x2: NODES[b].x, y2: NODES[b].y }} transition={{ duration: 0.12, delay: i * 0.1, ease: "easeInOut" }} />
            ))}
          </svg>
          {EDGES.map(([a, b, label]) => (
            <span key={a + b} className="absolute -translate-x-1/2 -translate-y-1/2 rounded-full bg-card px-1.5 text-[11px] text-muted-foreground" style={{ left: `${(NODES[a].x + NODES[b].x) / 2}%`, top: `${(NODES[a].y + NODES[b].y) / 2}%` }}>{label}</span>
          ))}
          {Object.entries(NODES).map(([id, node]) => (
            <Node key={id} id={id} node={node} ioa={ioa} on={path.includes(id)} current={path.at(-1) === id} />
          ))}
        </div>
        <p className="text-xs text-muted-foreground">These are fixed rules from the medical definition. The risk score is worked out separately.</p>
      </CardContent>
    </Card>
  );
}
