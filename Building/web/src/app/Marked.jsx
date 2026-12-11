import { cn } from "cn";

// Text with highlighted spans. React escapes everything, so note text is never treated as markup.
export default function Marked({ text, spans, className = "rounded-2xl bg-white/[0.04] p-4 text-sm" }) {
  const out = [];
  let at = 0;
  [...spans].sort((a, b) => a.start - b.start).forEach((s, i) => {
    if (s.start === null || s.start < at) return;
    out.push(text.slice(at, s.start));
    out.push(<mark key={i + (s.strong ? "!" : "")} title={s.title} className={cn(s.strong ? "broken" : s.plain ? "rounded bg-white/10 px-0.5 text-inherit" : "watched")}>{text.slice(s.start, s.end)}</mark>);
    at = s.end;
  });
  out.push(text.slice(at));
  return <div className={cn("leading-relaxed whitespace-pre-wrap", className)}>{out}</div>;
}
