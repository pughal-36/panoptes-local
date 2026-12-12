"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ScanLine,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  ClipboardList,
  ArrowRight,
  Lock,
  FileText,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { StatusBadge } from "@/components/compliance/status-badge";
import {
  EmptyState,
  ErrorBanner,
  LoadingCards,
} from "@/components/layout/feedback-states";
import { ApiError, getInspections, getPresets } from "@/services/api";
import { useAuth } from "@/hooks/use-auth";
import type { InspectionSummary, PackagingPreset } from "@/types/panoptes";

export function DashboardView() {
  const { user, loading: authLoading } = useAuth();
  const [inspections, setInspections] = useState<InspectionSummary[]>([]);
  const [presets, setPresets] = useState<PackagingPreset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [requiresAuth, setRequiresAuth] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    setRequiresAuth(false);

    try {
      const [presetData, inspectionData] = await Promise.all([
        getPresets().catch(() => [] as PackagingPreset[]),
        getInspections().catch((err) => {
          if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
            setRequiresAuth(true);
            return [] as InspectionSummary[];
          }
          throw err;
        }),
      ]);
      setPresets(presetData);
      setInspections(inspectionData);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load inspection overview."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (authLoading) return;
    let active = true;
    Promise.resolve().then(async () => {
      if (!active) return;
      await loadData();
    });
    return () => {
      active = false;
    };
  }, [authLoading, user, loadData]);

  const metrics = useMemo(() => {
    const total = inspections.length;
    const passed = inspections.filter((i) => i.status === "PASS").length;
    const failed = inspections.filter((i) => i.status === "FAIL").length;
    const review = inspections.filter((i) => i.status === "REVIEW").length;
    return { total, passed, failed, review };
  }, [inspections]);

  const recent = useMemo(() => inspections.slice(0, 6), [inspections]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Inspection Overview
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Real-time packaged commodity screening metrics under Legal Metrology
            (Packaged Commodities) Rules, 2011.
          </p>
        </div>
        <Button asChild size="default" className="shrink-0">
          <Link href="/inspections/new">
            <ScanLine className="mr-2 h-4 w-4" />
            New Inspection
          </Link>
        </Button>
      </div>

      {requiresAuth && (
        <Alert>
          <Lock className="h-4 w-4" />
          <AlertTitle>Sign in to view your inspection records</AlertTitle>
          <AlertDescription className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <span>
              Inspection history and evidence PDFs are protected. Sign in as a
              citizen or enforcement inspector to view saved records, or run a
              new screening inspection after signing in.
            </span>
            <Button asChild size="sm" variant="default" className="shrink-0">
              <Link href="/login">Sign In</Link>
            </Button>
          </AlertDescription>
        </Alert>
      )}

      {error && <ErrorBanner message={error} onRetry={loadData} />}

      {loading ? (
        <LoadingCards count={4} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Total Inspections
              </CardTitle>
              <span className="flex h-7 w-7 items-center justify-center rounded-md border border-border bg-background text-foreground">
                <ClipboardList className="h-4 w-4" />
              </span>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold tabular-nums">{metrics.total}</div>
              <p className="mt-1 text-xs text-muted-foreground">
                {requiresAuth
                  ? "Sign in to load account records"
                  : "Persisted inspection records"}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Passed Checks
              </CardTitle>
              <span className="flex h-7 w-7 items-center justify-center rounded-md border border-[var(--status-pass-border)] bg-[var(--status-pass-surface)] text-[var(--status-pass)]">
                <CheckCircle2 className="h-4 w-4" />
              </span>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold tabular-nums text-[var(--status-pass)]">
                {metrics.passed}
              </div>
              <p className="mt-1 text-xs text-muted-foreground">
                All mandatory declarations detected
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Failed Inspections
              </CardTitle>
              <span className="flex h-7 w-7 items-center justify-center rounded-md border border-[var(--status-fail-border)] bg-[var(--status-fail-surface)] text-[var(--status-fail)]">
                <XCircle className="h-4 w-4" />
              </span>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold tabular-nums text-[var(--status-fail)]">
                {metrics.failed}
              </div>
              <p className="mt-1 text-xs text-muted-foreground">
                One or more statutory violations
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Manual Review Required
              </CardTitle>
              <span className="flex h-7 w-7 items-center justify-center rounded-md border border-[var(--status-review-border)] bg-[var(--status-review-surface)] text-[var(--status-review)]">
                <AlertTriangle className="h-4 w-4" />
              </span>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold tabular-nums text-[var(--status-review)]">
                {metrics.review}
              </div>
              <p className="mt-1 text-xs text-muted-foreground">
                Ambiguous or marginal OCR readings
              </p>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Status distribution summary when real inspections exist */}
      {!loading && metrics.total > 0 && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Verdict Distribution</CardTitle>
            <CardDescription>
              Proportional breakdown across {metrics.total} recorded inspection
              {metrics.total === 1 ? "" : "s"}.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            <div className="flex h-3 w-full overflow-hidden rounded-full border border-border bg-background">
              {metrics.passed > 0 && (
                <div
                  style={{ width: `${(metrics.passed / metrics.total) * 100}%` }}
                  className="bg-[var(--status-pass)]"
                  title={`PASS: ${metrics.passed}`}
                />
              )}
              {metrics.review > 0 && (
                <div
                  style={{ width: `${(metrics.review / metrics.total) * 100}%` }}
                  className="bg-[var(--secondary)]"
                  title={`REVIEW: ${metrics.review}`}
                />
              )}
              {metrics.failed > 0 && (
                <div
                  style={{ width: `${(metrics.failed / metrics.total) * 100}%` }}
                  className="bg-[var(--primary)]"
                  title={`FAIL: ${metrics.failed}`}
                />
              )}
            </div>
            <div className="flex flex-wrap gap-4 text-xs text-muted-foreground">
              <span>PASS: {metrics.passed}</span>
              <span>REVIEW REQUIRED: {metrics.review}</span>
              <span>FAIL: {metrics.failed}</span>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Recent activity */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">Recent Inspections</CardTitle>
              <CardDescription>
                Latest packaged commodity label audits from the database.
              </CardDescription>
            </div>
            <Button asChild variant="ghost" size="sm">
              <Link href="/history">
                View all
                <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
              </Link>
            </Button>
          </CardHeader>
          <CardContent>
            {loading ? (
              <p className="text-sm text-muted-foreground">Loading activity...</p>
            ) : recent.length === 0 ? (
              <EmptyState
                title={requiresAuth ? "Authentication required" : "No inspections recorded yet"}
                description={
                  requiresAuth
                    ? "Sign in to view your inspection history and compliance evidence."
                    : "Run your first label inspection using an uploaded image, camera capture, or demo preset."
                }
                action={
                  <Button asChild size="sm">
                    <Link href={requiresAuth ? "/login" : "/inspections/new"}>
                      {requiresAuth ? "Sign In" : "Start Inspection"}
                    </Link>
                  </Button>
                }
              />
            ) : (
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Case ID</TableHead>
                      <TableHead>Brand / Packer</TableHead>
                      <TableHead>Category</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Action</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {recent.map((item) => (
                      <TableRow key={item.id}>
                        <TableCell className="font-mono text-xs font-medium">
                          {item.caseId}
                        </TableCell>
                        <TableCell className="max-w-[200px] truncate">
                          {item.brand}
                        </TableCell>
                        <TableCell className="text-xs text-muted-foreground">
                          {item.category}
                        </TableCell>
                        <TableCell>
                          <StatusBadge status={item.status} compact />
                        </TableCell>
                        <TableCell className="text-right">
                          <Button asChild variant="outline" size="sm">
                            <Link href={`/inspections/${item.id}`}>
                              <FileText className="mr-1.5 h-3.5 w-3.5" />
                              Inspect
                            </Link>
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Demo presets quick launch */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Sample Screening Presets</CardTitle>
            <CardDescription>
              Reference synthetic labels across food, beverage, cosmetic, and
              electronics categories.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {presets.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                Presets will appear once the API server is reachable.
              </p>
            ) : (
              presets.map((preset) => (
                <Link
                  key={preset.id}
                  href={`/inspections/new?preset=${encodeURIComponent(preset.id)}`}
                  className="flex items-start justify-between gap-3 rounded-lg border border-border bg-card p-3 transition-colors hover:border-primary"
                >
                  <div className="min-w-0">
                    <div className="truncate text-sm font-medium text-foreground">
                      {preset.title}
                    </div>
                    <div className="mt-0.5 text-xs text-muted-foreground">
                      {preset.category} · {preset.pdp_area} cm²
                    </div>
                  </div>
                  <StatusBadge status={preset.expected_verdict} compact />
                </Link>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
