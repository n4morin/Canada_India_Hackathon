import { LoaderCircle } from "lucide-react";
import { motion } from "motion/react";

// What else could be going on, set out the way a doctor weighs it up.
export default function Causes({ fit }) {
  if (!fit || fit.status === "error") return null;
  const loading = fit.status === "loading";
  const others = loading ? [] : fit.diagnoses.filter((d) => d.name !== "Heart attack").sort((a, b) => a.points_away.length - b.points_away.length);
  if (!loading && !others.length) return null;
  const items = (list) => list.length ? <ul className="space-y-1">{list.map((x) => <li key={x}>{x}</li>)}</ul> : <span className="text-muted-foreground">Nothing</span>;
  return (
    <section className="space-y-5" data-testid="causes">
      <h3 className="flex items-center gap-3 text-xl font-medium tracking-tight">Other possible conditions (differential diagnosis){loading && <LoaderCircle className="size-4 animate-spin text-muted-foreground" />}</h3>
      {!loading && (
        <div className="overflow-hidden rounded-3xl border">
          <div className="hidden grid-cols-3 gap-8 px-6 py-3.5 text-sm text-muted-foreground sm:grid"><span /><span>Points to it</span><span>Points away</span></div>
          {others.map((d, i) => (
            <motion.div key={d.name} initial={{ opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2, delay: i * 0.05 }} className="grid gap-x-8 gap-y-3 border-t px-6 py-5 sm:grid-cols-3">
              <span className="text-lg leading-snug font-medium">{d.name}</span>
              <div><p className="mb-1 text-sm text-muted-foreground sm:hidden">Points to it</p>{items(d.points_to)}</div>
              <div><p className="mb-1 text-sm text-muted-foreground sm:hidden">Points away</p>{items(d.points_away)}</div>
            </motion.div>
          ))}
        </div>
      )}
    </section>
  );
}
