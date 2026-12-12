import { InspectionDetailView } from "@/components/inspections/inspection-detail-view";

export default async function InspectionDetailPage({
  params,
}: {
  params: Promise<{ inspectionId: string }>;
}) {
  const { inspectionId } = await params;
  return <InspectionDetailView inspectionId={inspectionId} />;
}
