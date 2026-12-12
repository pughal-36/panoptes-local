"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, FileDown, FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { OcrEvidenceViewer } from "@/components/compliance/ocr-evidence-viewer";
import { RuleBreakdown } from "@/components/compliance/rule-breakdown";
import { StatusBadge } from "@/components/compliance/status-badge";
import { ErrorBanner, LoadingCards } from "@/components/layout/feedback-states";
import {
  fetchAuthorizedBlobUrl,
  getInspectionDetail,
} from "@/services/api";
import { useAuth } from "@/hooks/use-auth";
import type { InspectionDetail } from "@/types/panoptes";

export function InspectionDetailView({
  inspectionId,
}: {
  inspectionId: string;
}) {
  const { user } = useAuth();
  const [detail, setDetail] = useState<InspectionDetail | null>(null);
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getInspectionDetail(inspectionId);
      setDetail(data);
      if (data.image_url) {
        try {
          const blobUrl = await fetchAuthorizedBlobUrl(data.image_url);
          setImageUrl(blobUrl);
        } catch {
          setImageUrl(null);
        }
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load inspection record."
      );
    } finally {
      setLoading(false);
    }
  }, [inspectionId]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(async () => {
      if (active) await loadDetail();
    });
    return () => {
      active = false;
    };
  }, [loadDetail]);

  useEffect(() => {
    return () => {
      if (imageUrl && imageUrl.startsWith("blob:")) {
        URL.revokeObjectURL(imageUrl);
      }
    };
  }, [imageUrl]);

  const handleDownloadPdf = async () => {
    if (!detail?.pdf_url) return;
    setDownloadingPdf(true);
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
      setDownloadingPdf(false);
    }
  };

  if (loading) {
    return <LoadingCards count={4} />;
  }

  if (error || !detail) {
    return (
      <div className="space-y-4">
        <Button asChild variant="outline" size="sm">
          <Link href="/history">
            <ArrowLeft className="mr-1.5 h-3.5 w-3.5" />
            Back to History
          </Link>
        </Button>
        <ErrorBanner
          message={error ?? "Inspection record not found."}
          onRetry={loadDetail}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <Button asChild variant="ghost" size="sm" className="-ml-2">
              <Link href="/history">
                <ArrowLeft className="mr-1 h-4 w-4" />
                History
              </Link>
            </Button>
            <StatusBadge status={detail.status} />
            <span className="font-mono text-xs text-muted-foreground">
              {detail.caseId}
            </span>
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            {detail.brand}
          </h1>
          <p className="text-sm text-muted-foreground">
            {detail.category} · PDP Area {detail.area} cm² · {detail.location} ·{" "}
            {detail.time}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={handleDownloadPdf}
            disabled={downloadingPdf}
          >
            <FileDown className="mr-1.5 h-4 w-4" />
            {downloadingPdf ? "Downloading..." : "Download PDF"}
          </Button>
          <Button asChild size="sm">
            <Link href={`/reports/${detail.id}`}>
              <FileText className="mr-1.5 h-4 w-4" />
              Report View
            </Link>
          </Button>
        </div>
      </div>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Evidence Metadata</CardTitle>
          <CardDescription>
            Cryptographic hash of the submitted image file at ingestion time.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 text-xs sm:grid-cols-3">
          <div>
            <span className="text-muted-foreground">Submitted By</span>
            <p className="mt-0.5 font-medium text-foreground">
              {detail.userIdentifier} ({detail.userRole})
            </p>
          </div>
          <div>
            <span className="text-muted-foreground">Jurisdiction</span>
            <p className="mt-0.5 font-medium text-foreground">
              {detail.location} ({detail.pincode ?? "—"})
            </p>
          </div>
          <div>
            <span className="text-muted-foreground">Image SHA-256</span>
            <p className="mt-0.5 truncate font-mono text-foreground">
              {detail.evidence_sha256 ?? "Not recorded"}
            </p>
          </div>
        </CardContent>
      </Card>

      <OcrEvidenceViewer
        imageSrc={imageUrl}
        extractedText={detail.extracted_text}
        symbols={detail.symbols}
        complianceStatus={detail.status}
      />

      <RuleBreakdown
        caseId={detail.caseId}
        complianceStatus={detail.status}
        totalViolations={detail.total_violations ?? 0}
        rules={detail.rules}
        senderId={user?.username ?? detail.userIdentifier}
      />
    </div>
  );
}
