import { cn } from "cn";

// Text with highlighted spans. React escapes everything, so note text is never treated as markup.
export default function Marked({ text, spans }) {
  const out = [];
  let at = 0;
  [...spans].sort((a, b) => a.start - b.start).forEach((s, i) => {
    if (s.start === null || s.start < at) return;
    out.push(text.slice(at, s.start));
    out.push(<mark key={i} title={s.title} className={cn("border-b-2 border-ring bg-accent", s.strong && "border-b-4 border-foreground bg-[#ffe66b]")}>{text.slice(s.start, s.end)}</mark>);
    at = s.end;
  });
  out.push(text.slice(at));
  return <div className="rounded-md border p-3 text-sm whitespace-pre-wrap">{out}</div>;
}
