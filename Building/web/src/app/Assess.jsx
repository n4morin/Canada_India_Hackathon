import { troponins } from "@/lib/risk";
import DecisionFlow from "./DecisionFlow";
import DoesntFit from "./DoesntFit";
import Note from "./Note";
import { Part, Screen } from "./Stepper";

export default function Assess({ c, explanation, broken, run, busy, goTo, setup }) {
  const written = c.doctor_notes.length > 0;
  const retested = troponins(c.record).length > 1;
  const watching = c.watches.filter((w) => w.status === "waiting" && !w.decision).length;
  return (
    <Screen title="Here's what we know so far"
      hint={!written ? "Write your assessment to carry on." : watching ? `We'll tell you if a result goes against ${watching === 1 ? "a sentence" : "any of the sentences"} you wrote.` : null}
      action={retested ? "Next: decide" : "Next: retest"} onAction={() => goTo(retested ? "decide" : "retest")} disabled={!written}>
      <DecisionFlow key={c.id} view={{ record: c.record, risk: c.risk, build_up: c.build_up, explanation }} />
      <Part title={written ? "Your assessment" : "What do you think is going on?"}>
        {setup.options.llm_key || written ? null : <p className="text-sm text-muted-foreground">Notes can't be checked without a Cohere key.</p>}
        <Note key={c.id} c={c} broken={broken} run={run} busy={busy} placeholder="Write it the way you always do" example={c.label === "Mr. Shah" ? setup.options.example_note : null} />
      </Part>
      <DoesntFit key={c.id + "fit"} fit={c.fit} />
    </Screen>
  );
}
