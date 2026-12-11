import { cn } from "cn";

const clean = (s) => s.replace(/[₀-₉]/g, (d) => "₀₁₂₃₄₅₆₇₈₉".indexOf(d)).replace(/\*\*|\\(?=[.()*_-])/g, "").replace(/#+\s/g, "");

// text[a, b) with the highlighted spans that fall inside it. React escapes everything, so a note is never treated as markup.
function Run({ text, a, b, spans, onMark }) {
  const out = [];
  let at = a;
  for (const s of spans) {
    if (s.end <= at || s.start >= b) continue;
    const from = Math.max(s.start, at), to = Math.min(s.end, b);
    out.push(clean(text.slice(at, from)));
    const typo = s.kind === "typo";
    out.push(<mark key={from} title={typo ? "Fix this" : s.label} className={s.kind || "found"}
      style={{ animationDelay: `${Math.min(900, s.i * 18)}ms` }}
      {...(typo && onMark ? { "data-typo": s.id, onClick: (e) => { e.stopPropagation(); onMark(s, e); } } : {})}>
      {clean(text.slice(from, to))}</mark>);
    at = to;
  }
  out.push(clean(text.slice(at, b)));
  return out;
}

// A hospital note, laid out as a document. Handles the bits of Markdown notes use: headings, lists and tables.
export default function Doc({ text, spans, className, onMark }) {
  let end = 0;
  const marks = [...spans].filter((s) => s.start !== null).sort((x, y) => x.start - y.start).filter((s) => { if (s.start < end) return false; end = s.end; return true; }).map((s, i) => ({ ...s, i }));
  const blocks = [];
  let at = 0;
  for (const line of text.split("\n")) {
    const start = at, trimmed = line.trim();
    at += line.length + 1;
    if (!trimmed) continue;
    const run = (from, to) => <Run text={text} a={from} b={to} spans={marks} onMark={onMark} />;
    if (/^\|[\s:|-]+\|?$/.test(trimmed)) continue; // the rule under a table's header
    if (trimmed.startsWith("|")) {
      const cells = [];
      for (const m of line.matchAll(/[^|]+/g)) if (m[0].trim()) cells.push([start + m.index + m[0].search(/\S/), start + m.index + m[0].trimEnd().length]);
      const last = blocks.at(-1);
      if (last?.type === "table") last.rows.push(cells.map(([x, y]) => run(x, y)));
      else blocks.push({ type: "table", rows: [], start }); // the header row itself says little
    } else {
      const head = /^#+\s/.test(trimmed), bullet = /^\s*[*-]\s+/.exec(line);
      const from = start + (head ? line.search(/[^#\s*]/) : bullet ? bullet[0].length : line.search(/\S/));
      blocks.push({ type: head ? "head" : bullet ? "bullet" : "line", body: run(from, start + line.trimEnd().length), start });
    }
  }
  return (
    <div className={cn("text-[0.95rem] leading-relaxed", className)}>
      {blocks.map((b) => b.type === "head" ? <h4 key={b.start} className="mt-7 mb-2 text-base font-medium text-foreground first:mt-0">{b.body}</h4>
        : b.type === "bullet" ? <p key={b.start} className="pl-4 -indent-4"><span className="inline-block w-4 indent-0 text-muted-foreground">·</span>{b.body}</p>
          : b.type === "line" ? <p key={b.start} className="my-1.5">{b.body}</p>
            : <div key={b.start} className="my-2">{b.rows.map((cells, i) => <div key={i} className="grid grid-cols-2 gap-4 border-b border-white/[0.06] py-1 last:border-0">{cells.map((x, j) => <span key={j} className={j ? "" : "text-muted-foreground"}>{x}</span>)}</div>)}</div>)}
    </div>
  );
}
