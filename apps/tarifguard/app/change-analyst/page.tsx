import { Suspense } from "react";

import { AiPage } from "@/components/ai/AiPage";

/** The main page of the project work; which of its views is open stands in the address, so it is drawn in the browser. */
export default function ChangeAnalystPage() {
  return (
    <Suspense>
      <AiPage />
    </Suspense>
  );
}
