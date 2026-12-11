import { cn } from "cn";
import { TriangleAlert } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import Doc from "./Doc";
import { Reading } from "./Home";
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

// The stage between parsing and reading: the note as parsed, with medication names the wordlist
// doesn't recognise marked in yellow. Corrections happen here, and nothing is read until they're done.
export default function Check({ docs: files, send, byHand, busy }) {
  const [at, setAt] = useState(0);
  const [edits, setEdits] = useState({});   // name -> suggestion, applied everywhere it appears
  const [gone, setGone] = useState({});      // name -> true, dismissed
  const card = useRef(null);

  // The spelling is checked before anything is read. If there's nothing to fix, carry straight on.
  const [docs, setDocs] = useState(null);
  useEffect(() => {
    let live = true;
    const good = files.filter((d) => !d.error && (d.text || "").trim().length >= 20);
    const done = (found) => {
      if (!live) return;
      const all = files.map((d) => ({ ...d, typos: found.find((x) => x.text === d.text)?.typos || [] }));
      if (good.length && all.every((d) => !d.error && !d.typos.length)) send("/inbox/checked", { items: good.map((d) => ({ text: d.text, example: d.example || null })) });
      else setDocs(all);
    };
    if (good.length) api("/check/texts", { items: good.map((d) => ({ name: d.name.slice(0, 120), text: d.text })) }).then(done, () => done([]));
    else done([]);
    return () => { live = false; };
  }, [files]); // eslint-disable-line

  // What each doc looks like once the accepted corrections are applied.
  const shown = useMemo(() => (docs || []).map((d) => {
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

  if (!docs) return <Reading job={{ status: "reading", text: files[0]?.text || "", label: /\bpatient(?:\s+name)?\b[\s*:_]*:[\s*_]*([^\n*|]{2,60}?)(?=\s{2,}|[\n*|]|$)/i.exec(files[0]?.text || "")?.[1].trim() }} byHand={byHand} />;
  return (
    <Screen title="Check the spelling" lead={shown.some((d) => d.typos.length) ? "Click a yellow word to fix it." : "No mistakes found."}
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
