import { PANEL } from "../styles.ts";
import { DuplicatesPanel } from "./DuplicatesPanel.tsx";
import type { OperatorProps } from "./queries.ts";
import { ReviewPanel } from "./ReviewPanel.tsx";
import { SubmissionList } from "./SubmissionList.tsx";

/** Everything that waits for a person. What a reader sent comes first. */
export function DecisionsTab(props: OperatorProps) {
  return (
    <>
      <section className={`${PANEL} p-5`}>
        <SubmissionList {...props} />
      </section>
      <section className={`${PANEL} p-5`}>
        <DuplicatesPanel {...props} />
      </section>
      <section className={`${PANEL} p-5`}>
        <ReviewPanel {...props} />
      </section>
    </>
  );
}
