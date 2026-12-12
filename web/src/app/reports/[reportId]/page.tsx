import { ReportView } from "@/components/reports/report-view";

export default async function ReportDetailPage({
  params,
}: {
  params: Promise<{ reportId: string }>;
}) {
  const { reportId } = await params;
  return <ReportView reportId={reportId} />;
}
