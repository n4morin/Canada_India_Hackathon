import { cn } from "cn";
import { TriangleAlert } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import Doc from "./Doc";
import { Screen } from "./Stepper";

const cased = (suggestion, original) =>
  original[0] === original[0].toUpperCase() ? suggestion[0].toUpperCase() + suggestion.slice(1) : suggestion;

const mentions = (name, text) => {
  try {
    return [...text.matchAll(new RegExp(`(?<!\\w)${name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?!\\w)`, "gi"))];
  } catch {
    return [];
  }
};

// The stage between parsing and reading: the note as parsed, with medication names RxNorm doesn't
// recognise marked in yellow. Corrections happen here, before anything is extracted.
export default function Check({ docs, send, byHand, busy }) {
  const [at, setAt] = useState(0);
  const [edits, setEdits] = useState({});   // name -> suggestion, applied everywhere it appears
  const [gone, setGone] = useState({});      // name -> true, dismissed
  const card = useRef(null);

  // What each doc looks like once the accepted corrections are applied.
  const shown = useMemo(() => docs.map((d) => {
    let text = d.text || "";
    for (const [name, suggestion] of Object.entries(edits))
      text = text.replace(new RegExp(`(?<!\\w)${name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?!\\w)`, "gi"), (m) => cased(suggestion, m));
    const typos = [...new Set((d.typos || []).filter((t) => !edits[t.original] && !gone[t.original]).map((t) => t))]
      .flatMap((t) => mentions(t.original, text).map((m) => ({ id: `${t.original}:${m.index}`, original: t.original, suggestion: t.suggestion, start: m.index, end: m.index + m[0].length, kind: "typo" })));
    return { ...d, text, typos };
  }), [docs, edits, gone]);

  const doc = shown[Math.min(at, shown.length - 1)];
  const items = shown.filter((d) => !d.error && (d.text || "").trim().length >= 20).map((d) => ({ text: d.text, example: d.example || null }));
  const read = () => send("/inbox/checked", { items });
  const [box, setBox] = useState(null); // the correction card: {typo, top, left}
  const open = (typo, e) => {
    const r = e.target.getBoundingClientRect(), c = card.current.getBoundingClientRect();
    setBox({ typo, top: r.bottom - c.top + 8, left: Math.min(r.left - c.left, c.width - 300) });
  };
  const choose = (typo, how) => {
    how === "accept" ? setEdits((old) => ({ ...old, [typo.original]: typo.suggestion })) : setGone((old) => ({ ...old, [typo.original]: true }));
    setBox(null);
  };

  return (
    <Screen title="Check the reading" lead="Yellow marks are possible typos: medication names RxNorm doesn't recognise. Click one to see the correction. Nothing is read until you continue."
      action={items.length ? (items.length === 1 ? "Read the note" : `Read ${items.length} notes`) : null} onAction={read} disabled={busy}
      extra={<Button size="lg" variant="ghost" onClick={byHand}>Type it in</Button>}>
      {shown.length > 1 && (
        <div className="flex flex-wrap gap-2">
          {shown.map((d, i) => (
            <button key={i} onClick={() => { setAt(i); setBox(null); }}
              className={cn("rounded-full px-4 py-1.5 text-sm transition-colors", i === at ? "bg-primary text-primary-foreground" : "bg-white/[0.06] text-muted-foreground hover:text-foreground")}>
              {d.name}{d.error ? " ✕" : d.typos.length ? " ●" : ""}
            </button>
          ))}
        </div>
      )}
      {doc.error ? (
        <p className="flex items-center gap-3 rounded-2xl bg-act-soft p-4 text-sm"><TriangleAlert className="size-4 shrink-0 text-act" />{doc.name}: {doc.error}</p>
      ) : (
        <div className="mx-auto w-full max-w-3xl">
          <div className="mb-3 flex items-center gap-5 text-sm text-muted-foreground">
            <span className="flex items-center gap-2"><span className="legend typo" />Possible correction</span>
            <span className="ml-auto">{doc.typos.length || "No"} possible {doc.typos.length === 1 ? "typo" : "typos"}</span>
          </div>
          <div ref={card} onClick={() => setBox(null)} className="relative rounded-3xl bg-card p-6 sm:p-9" data-testid="check-doc">
            <Doc text={doc.text} spans={doc.typos} onMark={open} />
            {box && (
              <div className="absolute z-20 w-72 rounded-2xl border border-white/10 bg-popover p-4 text-sm shadow-lg" style={{ top: box.top, left: box.left }}>
                <p className="mb-3">Did you mean <b>{cased(box.typo.suggestion, box.typo.original)}</b>?</p>
                <p className="mb-3 text-muted-foreground"><mark className="typo">{box.typo.original}</mark> → <mark className="spot">{cased(box.typo.suggestion, box.typo.original)}</mark></p>
                <div className="flex gap-2">
                  <Button size="sm" disabled={busy} onClick={() => choose(box.typo, "accept")}>Accept</Button>
                  <Button size="sm" variant="ghost" disabled={busy} onClick={() => choose(box.typo, "dismiss")}>Dismiss</Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </Screen>
  );
}
