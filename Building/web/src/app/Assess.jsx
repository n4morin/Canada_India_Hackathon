import { api } from "@/lib/api";
import { troponins } from "@/lib/risk";
import Causes from "./Causes";
import Families from "./Families";
import { NoteCard, useNote } from "./Note";
import { Part, Screen } from "./Stepper";

export default function Assess({ c, explanation, run, busy, goTo, setup }) {
  const saved = c.doctor_notes.at(-1);
  const note = useNote(c, { ai: setup.options.llm_key, wanted: !saved });
  const to = troponins(c.record).length > 1 ? "decide" : "retest";
  const open = !saved || note.editing; // there's a note to check
  const accept = async () => { if (await run(() => api(`/cases/${c.id}/doctor_notes`, { text: note.text }))) { note.setEditing(false); goTo(to); } };
  return (
    <Screen title="Here's what we know so far" hint={note.writing ? "Cohere is writing the note." : open ? "Check the note below." : null}
      action={open ? "Looks right" : to === "decide" ? "Next: decide" : "Next: repeat troponin"} onAction={open ? accept : () => goTo(to)} disabled={busy || (open && !note.ready)}>
      <Families key={c.id} c={c} explanation={explanation} />
      <Causes fit={c.fit} />
      <Part title="The note"><NoteCard c={c} note={note} saved={saved} example={c.label === "Mr. Shah" ? setup.options.example_note : null} /></Part>
    </Screen>
  );
}
