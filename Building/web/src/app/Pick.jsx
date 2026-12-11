import { useId } from "react";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const NONE = "__none__"; // the select component does not allow an empty value

export default function Pick({ label, value, onChange, options, none }) {
  const id = useId();
  return (
    <div className="space-y-1">
      <Label htmlFor={id}>{label}</Label>
      <Select value={value || (none ? NONE : "")} onValueChange={(v) => onChange(v === NONE ? "" : v)}>
        <SelectTrigger id={id} className="w-full"><SelectValue placeholder="Choose" /></SelectTrigger>
        <SelectContent>
          {none && <SelectItem value={NONE}>{none}</SelectItem>}
          {options.map((o) => {
            const [v, text] = Array.isArray(o) ? o : [o, o];
            return <SelectItem key={v} value={v}>{text}</SelectItem>;
          })}
        </SelectContent>
      </Select>
    </div>
  );
}
