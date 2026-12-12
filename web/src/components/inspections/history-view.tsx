"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Search,
  Download,
  FileText,
  Trash2,
  Eye,
  ChevronLeft,
  ChevronRight,
  ScanLine,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { StatusBadge } from "@/components/compliance/status-badge";
import {
  EmptyState,
  ErrorBanner,
  LoadingCards,
} from "@/components/layout/feedback-states";
import {
  clearAllInspections,
  deleteInspection,
  fetchAuthorizedBlobUrl,
  getInspections,
} from "@/services/api";
import { useAuth } from "@/hooks/use-auth";
import type { InspectionSummary } from "@/types/panoptes";

const PAGE_SIZE = 10;

export function HistoryView() {
  const { user, loading: authLoading } = useAuth();
  const [records, setRecords] = useState<InspectionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [sortBy, setSortBy] = useState<"newest" | "oldest" | "brand" | "status">(
    "newest"
  );
  const [page, setPage] = useState(1);

  const [clearDialogOpen, setClearDialogOpen] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [clearing, setClearing] = useState(false);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getInspections();
      setRecords(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load inspection history."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (authLoading) return;
    let active = true;
    Promise.resolve().then(async () => {
      if (active) await loadHistory();
    });
    return () => {
      active = false;
    };
  }, [authLoading, user, loadHistory]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = records.filter((item) => {
      const matchesQuery =
        !q ||
        item.caseId.toLowerCase().includes(q) ||
        item.brand.toLowerCase().includes(q) ||
        item.location.toLowerCase().includes(q);
      const matchesCat =
        categoryFilter === "ALL" || item.category === categoryFilter;
      const matchesStatus =
        statusFilter === "ALL" || item.status === statusFilter;
      return matchesQuery && matchesCat && matchesStatus;
    });

    list.sort((a, b) => {
      if (sortBy === "oldest") return a.id - b.id;
      if (sortBy === "brand") return a.brand.localeCompare(b.brand);
      if (sortBy === "status") return a.status.localeCompare(b.status);
      return b.id - a.id;
    });
    return list;
  }, [records, search, categoryFilter, statusFilter, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginated = useMemo(
    () => filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE),
    [filtered, safePage]
  );

  const exportCsv = () => {
    const headers = [
      "Case ID",
      "Timestamp",
      "Brand",
      "Category",
      "PDP Area (cm2)",
      "Location",
      "Status",
      "Violations",
    ];
    const rows = filtered.map((item) => [
      item.caseId,
      item.time,
      `"${item.brand.replace(/"/g, '""')}"`,
      item.category,
      String(item.area),
      `"${item.location.replace(/"/g, '""')}"`,
      item.status,
      `"${item.violations.replace(/"/g, '""')}"`,
    ]);
    const csv = [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `panoptes-inspections-${Date.now()}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  };

  const exportJson = () => {
    const blob = new Blob([JSON.stringify(filtered, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `panoptes-inspections-${Date.now()}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  };

  const handlePdfDownload = async (item: InspectionSummary) => {
    try {
      const blobUrl = await fetchAuthorizedBlobUrl(item.pdf_url);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = `${item.caseId}.pdf`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 5000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to download PDF.");
    }
  };

  const handleDelete = async (id: number) => {
    setBusyId(id);
    try {
      await deleteInspection(id);
      setRecords((prev) => prev.filter((r) => r.id !== id));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to delete inspection."
      );
    } finally {
      setBusyId(null);
    }
  };

  const handleClearAll = async () => {
    setClearing(true);
    try {
      await clearAllInspections();
      setRecords([]);
      setClearDialogOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to clear history.");
    } finally {
      setClearing(false);
    }
  };

  const isInspector = user?.role === "INSPECTOR";

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Inspection History
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Search, filter, export, and audit stored commodity inspection records.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={exportCsv}
            disabled={filtered.length === 0}
          >
            <Download className="mr-1.5 h-3.5 w-3.5" />
            CSV
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={exportJson}
            disabled={filtered.length === 0}
          >
            <Download className="mr-1.5 h-3.5 w-3.5" />
            JSON
          </Button>
          {isInspector && records.length > 0 && (
            <Button
              variant="destructive"
              size="sm"
              onClick={() => setClearDialogOpen(true)}
            >
              <Trash2 className="mr-1.5 h-3.5 w-3.5" />
              Clear All
            </Button>
          )}
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadHistory} />}

      <Card>
        <CardHeader className="pb-4">
          <CardTitle className="text-base">Filters &amp; Search</CardTitle>
          <CardDescription>
            Showing {filtered.length} of {records.length} record
            {records.length === 1 ? "" : "s"}.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 md:grid-cols-4">
            <div className="relative md:col-span-1">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search case, brand, city..."
                className="pl-9"
                aria-label="Search inspections"
              />
            </div>

            <Select
              value={categoryFilter}
              onValueChange={(v) => {
                setCategoryFilter(v);
                setPage(1);
              }}
            >
              <SelectTrigger aria-label="Filter by category">
                <SelectValue placeholder="Category" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="ALL">All Categories</SelectItem>
                <SelectItem value="FOOD">Food</SelectItem>
                <SelectItem value="DRINKS">Drinks</SelectItem>
                <SelectItem value="SOAP">Soap</SelectItem>
                <SelectItem value="COSMETICS">Cosmetics</SelectItem>
                <SelectItem value="ELECTRONICS">Electronics</SelectItem>
              </SelectContent>
            </Select>

            <Select
              value={statusFilter}
              onValueChange={(v) => {
                setStatusFilter(v);
                setPage(1);
              }}
            >
              <SelectTrigger aria-label="Filter by status">
                <SelectValue placeholder="Status" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="ALL">All Statuses</SelectItem>
                <SelectItem value="PASS">PASS</SelectItem>
                <SelectItem value="FAIL">FAIL</SelectItem>
                <SelectItem value="REVIEW">REVIEW REQUIRED</SelectItem>
                <SelectItem value="EXEMPT">EXEMPT</SelectItem>
              </SelectContent>
            </Select>

            <Select
              value={sortBy}
              onValueChange={(v) => {
                setSortBy(v as "newest" | "oldest" | "brand" | "status");
                setPage(1);
              }}
            >
              <SelectTrigger aria-label="Sort records">
                <SelectValue placeholder="Sort by" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="newest">Newest first</SelectItem>
                <SelectItem value="oldest">Oldest first</SelectItem>
                <SelectItem value="brand">Brand (A–Z)</SelectItem>
                <SelectItem value="status">Status</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </CardContent>
      </Card>

      {loading ? (
        <LoadingCards count={4} />
      ) : paginated.length === 0 ? (
        <EmptyState
          title="No matching inspections"
          description={
            records.length === 0
              ? "No inspections are available for your account yet."
              : "Adjust your search query or filters to view matching records."
          }
          action={
            <Button asChild size="sm">
              <Link href="/inspections/new">
                <ScanLine className="mr-1.5 h-3.5 w-3.5" />
                New Inspection
              </Link>
            </Button>
          }
        />
      ) : (
        <Card>
          <CardContent className="pt-6">
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Case ID</TableHead>
                    <TableHead>Timestamp</TableHead>
                    <TableHead>Brand / Packer</TableHead>
                    <TableHead>Category</TableHead>
                    <TableHead>PDP Area</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {paginated.map((item) => (
                    <TableRow key={item.id}>
                      <TableCell className="font-mono text-xs font-medium">
                        {item.caseId}
                      </TableCell>
                      <TableCell className="whitespace-nowrap text-xs text-muted-foreground">
                        {item.time}
                      </TableCell>
                      <TableCell className="max-w-[200px] truncate font-medium">
                        {item.brand}
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground">
                        {item.category}
                      </TableCell>
                      <TableCell className="text-xs tabular-nums text-muted-foreground">
                        {item.area} cm²
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={item.status} compact />
                      </TableCell>
                      <TableCell className="text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <Button asChild variant="outline" size="sm">
                            <Link href={`/inspections/${item.id}`}>
                              <Eye className="mr-1 h-3.5 w-3.5" />
                              Details
                            </Link>
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => handlePdfDownload(item)}
                            title="Download Evidence PDF"
                          >
                            <FileText className="h-3.5 w-3.5" />
                            <span className="sr-only">Download PDF</span>
                          </Button>
                          {isInspector && (
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              disabled={busyId === item.id}
                              onClick={() => handleDelete(item.id)}
                              className="text-destructive hover:text-destructive"
                              title="Delete inspection"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              <span className="sr-only">Delete inspection</span>
                            </Button>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>

            {totalPages > 1 && (
              <div className="mt-4 flex items-center justify-between border-t border-border pt-4 text-xs text-muted-foreground">
                <span>
                  Page {safePage} of {totalPages}
                </span>
                <div className="flex gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={safePage <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    <ChevronLeft className="mr-1 h-3.5 w-3.5" />
                    Previous
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={safePage >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  >
                    Next
                    <ChevronRight className="ml-1 h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Dialog open={clearDialogOpen} onOpenChange={setClearDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Clear all inspection records?</DialogTitle>
            <DialogDescription>
              This permanently removes all stored inspection records from the
              database. Only enforcement inspectors can execute this operation.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setClearDialogOpen(false)}
              disabled={clearing}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleClearAll}
              disabled={clearing}
            >
              {clearing ? "Clearing..." : "Confirm Clear All"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
