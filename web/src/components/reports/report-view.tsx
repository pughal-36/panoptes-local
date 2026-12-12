"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, FileDown, Printer, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { StatusBadge } from "@/components/compliance/status-badge";
import { ErrorBanner, LoadingCards } from "@/components/layout/feedback-states";
import {
  fetchAuthorizedBlobUrl,
  getInspectionDetail,
} from "@/services/api";
import type { InspectionDetail } from "@/types/panoptes";

export function ReportView({ reportId }: { reportId: string }) {
  const [detail, setDetail] = useState<InspectionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getInspectionDetail(reportId);
      setDetail(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load report details."
      );
    } finally {
      setLoading(false);
    }
  }, [reportId]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(async () => {
      if (active) await load();
    });
    return () => {
      active = false;
    };
  }, [load]);

  const handleDownloadPdf = async () => {
    if (!detail?.pdf_url) return;
    setDownloading(true);
    try {
      const blobUrl = await fetchAuthorizedBlobUrl(detail.pdf_url);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = `${detail.caseId}.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(blobUrl), 5000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "PDF download failed.");
    } finally {
      setDownloading(false);
    }
  };

  if (loading) return <LoadingCards count={3} />;

  if (error || !detail) {
    return (
      <div className="space-y-4">
        <Button asChild variant="outline" size="sm">
          <Link href="/history">
            <ArrowLeft className="mr-1.5 h-3.5 w-3.5" />
            Back to History
          </Link>
        </Button>
        <ErrorBanner message={error ?? "Report not found."} onRetry={load} />
      </div>
    );
  }

  const ruleRows = Object.entries(detail.rules);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between print:hidden">
        <div className="flex items-center gap-3">
          <Button asChild variant="outline" size="sm">
            <Link href={`/inspections/${detail.id}`}>
              <ArrowLeft className="mr-1.5 h-3.5 w-3.5" />
              Back to Inspection
            </Link>
          </Button>
          <span className="font-mono text-sm text-muted-foreground">
            {detail.caseId}
          </span>
        </div>

        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => window.print()}>
            <Printer className="mr-1.5 h-4 w-4" />
            Print Summary
          </Button>
          <Button size="sm" onClick={handleDownloadPdf} disabled={downloading}>
            <FileDown className="mr-1.5 h-4 w-4" />
            {downloading ? "Downloading..." : "Download Forensic PDF"}
          </Button>
        </div>
      </div>

      <Alert>
        <ShieldAlert className="h-4 w-4" />
        <AlertTitle>Evidence Provenance &amp; Legal Screening Limitations</AlertTitle>
        <AlertDescription className="text-xs leading-relaxed">
          The SHA-256 digest below hashes the exact image bytes uploaded to
          Panoptes at inspection time to detect post-upload alteration. Automated
          OCR and rule checks provide preliminary screening support under Legal
          Metrology (Packaged Commodities) Rules, 2011; they do not constitute
          government certification or independent legal admissibility without
          statutory physical verification.
        </AlertDescription>
      </Alert>

      <Card>
        <CardHeader className="border-b border-border pb-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="text-xl">
                Panoptes Inspection Dossier — {detail.caseId}
              </CardTitle>
              <CardDescription>
                {detail.brand} · {detail.category} · PDP Area {detail.area} cm²
              </CardDescription>
            </div>
            <StatusBadge status={detail.status} />
          </div>
        </CardHeader>
        <CardContent className="space-y-6 pt-6">
          <div className="grid gap-4 rounded-lg border border-border bg-background p-4 text-xs sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <span className="text-muted-foreground">Submitted By</span>
              <p className="mt-1 font-medium">
                {detail.userIdentifier} ({detail.userRole})
              </p>
            </div>
            <div>
              <span className="text-muted-foreground">Jurisdiction</span>
              <p className="mt-1 font-medium">
                {detail.location} ({detail.pincode ?? "110001"})
              </p>
            </div>
            <div>
              <span className="text-muted-foreground">Recorded Timestamp</span>
              <p className="mt-1 font-medium">{detail.time}</p>
            </div>
            <div>
              <span className="text-muted-foreground">Image SHA-256 Digest</span>
              <p className="mt-1 break-all font-mono text-[11px]">
                {detail.evidence_sha256 ?? "Unavailable"}
              </p>
            </div>
          </div>

          <div>
            <h3 className="mb-3 text-sm font-semibold">
              Statutory Rule Evaluation Summary
            </h3>
            <div className="overflow-x-auto rounded-md border border-border">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Rule</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Extracted Evidence</TableHead>
                    <TableHead>Reasoning</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {ruleRows.map(([key, r]) => (
                    <TableRow key={key}>
                      <TableCell className="whitespace-nowrap font-medium text-xs">
                        {r.rule_ref || key}
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={r.status} compact />
                      </TableCell>
                      <TableCell className="max-w-[220px] font-mono text-xs">
                        {r.detected_value ?? "Not detected"}
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground">
                        {r.explanation}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
