import { Suspense } from "react";
import { ScannerWorkspace } from "@/components/scanner/scanner-workspace";
import { LoadingCards } from "@/components/layout/feedback-states";

export default function NewInspectionPage() {
  return (
    <Suspense fallback={<LoadingCards count={2} />}>
      <ScannerWorkspace />
    </Suspense>
  );
}
