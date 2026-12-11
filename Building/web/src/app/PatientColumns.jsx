import { cn } from "cn";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { num, pct, shownTier, TierBadge, TIERS } from "@/lib/risk";

export default function PatientColumns({ rows, selected, search, setSearch, open }) {
  return (
    <section className="space-y-3">
      <div className="flex items-center justify-between gap-4">
        <h2 className="text-xl font-semibold">ED patients by risk</h2>
        <Input id="search" type="search" aria-label="Search patients" placeholder="Search patients ( / )" className="max-w-xs bg-card" value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      <div className="grid items-start gap-4 md:grid-cols-3">
        {Object.keys(TIERS).map((tier) => {
          const mine = rows.filter((r) => shownTier(r.tier, r.has_troponin) === tier);
          return (
            <Card key={tier} data-column={tier} className={cn("gap-3 border-t-4", TIERS[tier].border)}>
              <CardHeader><CardTitle className="flex items-center justify-between"><TierBadge tier={tier} /><span className="text-sm text-muted-foreground">{mine.length}</span></CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {mine.map((r) => (
                  <button key={r.id} onClick={() => open(r.id)} aria-current={r.id === selected}
                    className={cn("w-full rounded-lg border-2 p-3 text-left transition-all hover:shadow-md", r.id === selected && "border-primary bg-accent")}>
                    <span className="flex items-baseline justify-between gap-2"><b>{r.label}</b><span className={cn("text-2xl font-bold tabular-nums", TIERS[tier].text)}>{pct(r.probability)}</span></span>
                    <span className="block text-sm">{num(r.age)} {r.sex}. {r.reason}</span>
                    <span className="block text-sm text-muted-foreground">{r.has_troponin ? `Last troponin at ${num(r.last_troponin_h)} h` : "No troponin"}</span>
                    {r.unresolved > 0 && <Badge className="mt-1">Written assessment no longer holds</Badge>}
                  </button>
                ))}
                {!mine.length && <p className="text-sm text-muted-foreground">None</p>}
              </CardContent>
            </Card>
          );
        })}
      </div>
    </section>
  );
}
