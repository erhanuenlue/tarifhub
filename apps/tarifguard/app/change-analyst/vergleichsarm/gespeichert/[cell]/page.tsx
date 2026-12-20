import { StoredRunPage } from "@/components/analyst/StoredRunView";

/** One stored run of the comparison page (V01 to V04), where a model wrote the statements; opened
 * from /change-analyst/gespeichert. */
export default function StoredComparisonRunPage() {
  return <StoredRunPage path="vergleich" />;
}
