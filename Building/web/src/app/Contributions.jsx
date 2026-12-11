import { cn } from "cn";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { num } from "@/lib/risk";
import Hover from "./Hover";

const FILL = { High: "default", Moderate: "secondary", Low: "outline" };
const GRID = "grid grid-cols-[13rem_1fr_6rem] items-center gap-3";

export default function Contributions({ explanation }) {
  const rows = explanation.contributions;
  const max = Math.max(...rows.flatMap((r) => [Math.abs(r.low), Math.abs(r.high), Math.abs(r.points)]), 0.01);
  const x = (v) => 50 + (v / max) * 50; // percent along the track, zero in the middle

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">What is driving the risk</CardTitle>
        <CardDescription>Bars to the right raise risk, bars to the left lower it. The thin line is the spread across 8 sub-models.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-1">
        <div className={cn(GRID, "text-xs text-muted-foreground")}><span>Factor</span><span className="flex justify-between"><span>Lowers</span><span>Raises</span></span><span>Confidence</span></div>
        {rows.map((r) => (
          <Hover key={r.factor} trigger={
            <button data-factor={r.factor} className={cn(GRID, "w-full rounded-md py-1.5 text-left hover:bg-accent")}>
              <span className="text-sm leading-tight">{r.label}{!r.recorded && <span className="block text-xs text-muted-foreground">not recorded</span>}</span>
              <span className="relative h-6">
                <span className="absolute inset-y-0 left-1/2 w-px bg-input" />
                <span className={cn("absolute top-1 h-4 rounded-sm transition-all duration-500", r.points > 0 ? "bg-primary" : "bg-input", !r.recorded && "opacity-50")}
                  style={{ left: `${Math.min(50, x(r.points))}%`, width: `${Math.abs(x(r.points) - 50)}%` }} />
                <span className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-foreground" style={{ left: `${x(r.low)}%`, width: `${x(r.high) - x(r.low)}%` }} />
              </span>
              <Badge variant={FILL[r.confidence]}>{r.confidence}</Badge>
            </button>}>
            <p className="font-semibold">{r.label}</p>
            <p className="text-sm">{!r.recorded ? "Not recorded. The effect comes from it being absent." : r.value === null ? "Combination of two inputs." : `Model input value: ${num(r.value)}.`}</p>
            <table className="mt-2 w-full text-sm"><tbody>
              <tr><td>Contribution</td><td className="text-right tabular-nums">{r.points > 0 ? "+" : ""}{r.points} log-odds</td></tr>
              <tr><td>Range over sub-models</td><td className="text-right tabular-nums">{r.low} to {r.high}</td></tr>
              <tr><td>Agree on direction</td><td className="text-right tabular-nums">{r.agree} of {r.bags}</td></tr>
            </tbody></table>
          </Hover>
        ))}
        <p className="pt-2 text-xs text-muted-foreground">High: all sub-models agree and vary little. Moderate: at least 7 of 8 agree. Low: fewer. Contributions are from the boosting half of the model.</p>
      </CardContent>
    </Card>
  );
}
