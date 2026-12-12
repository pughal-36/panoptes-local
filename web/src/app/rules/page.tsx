"use client";

import { useCallback, useEffect, useState } from "react";
import { BookOpen, Ruler, Scale } from "lucide-react";
import { Badge } from "@/components/ui/badge";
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
import { ErrorBanner, LoadingCards } from "@/components/layout/feedback-states";
import { getRules } from "@/services/api";
import type { RulesResponse } from "@/types/panoptes";

export default function RulesReferencePage() {
  const [data, setData] = useState<RulesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRules = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getRules();
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load rules reference."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getRules()
      .then((res) => {
        if (active) {
          setData(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Failed to load rules reference."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-foreground">
          PCR 2011 Statutory Rules Reference
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Configured Legal Metrology (Packaged Commodities) Rules, 2011 checks
          and Rule 7 Table II thresholds loaded from the Panoptes backend.
        </p>
      </div>

      <Alert>
        <Scale className="h-4 w-4" />
        <AlertTitle>Reference Scope</AlertTitle>
        <AlertDescription className="text-xs">
          Rule descriptions reflect the active deterministic checks configured in
          Panoptes (PCR 2011 baseline). Always consult official Gazette
          notifications from the Department of Consumer Affairs for statutory
          amendments or commodity-specific exemptions.
        </AlertDescription>
      </Alert>

      {error && <ErrorBanner message={error} onRetry={loadRules} />}

      {loading ? (
        <LoadingCards count={4} />
      ) : data ? (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <BookOpen className="h-4 w-4 text-muted-foreground" />
                Configured Validation Rules ({data.rules.length})
              </CardTitle>
              <CardDescription>
                Principal checks executed on each inspected package label.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {data.rules.map((rule) => (
                <div
                  key={rule.id}
                  className="rounded-lg border border-border p-4 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-sm">{rule.title}</span>
                      <Badge variant="outline" className="font-mono text-xs">
                        {rule.rule_reference}
                      </Badge>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="secondary" className="text-xs">
                        {rule.category}
                      </Badge>
                      <Badge
                        variant={rule.is_mandatory ? "default" : "outline"}
                        className="text-xs"
                      >
                        {rule.is_mandatory ? "Mandatory" : "Conditional"}
                      </Badge>
                    </div>
                  </div>
                  <p className="text-sm text-muted-foreground">
                    {rule.description}
                  </p>
                  <div className="flex flex-wrap justify-between gap-2 text-xs text-muted-foreground pt-1">
                    <span>
                      Default Code:{" "}
                      <code className="font-mono text-foreground">
                        {rule.error_code}
                      </code>
                    </span>
                    <span>Penalty Ref: {rule.penalty}</span>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Ruler className="h-4 w-4 text-muted-foreground" />
                Rule 7, Table II — Minimum Numeral Height Thresholds
              </CardTitle>
              <CardDescription>
                Minimum height of numerals and letters based on Principal
                Display Panel (PDP) surface area.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Rule Reference</TableHead>
                    <TableHead>PDP Area Range (cm²)</TableHead>
                    <TableHead>Minimum Height (mm)</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.thresholds.map((t, idx) => (
                    <TableRow key={idx}>
                      <TableCell className="font-medium text-xs">
                        {t.reference}
                      </TableCell>
                      <TableCell className="font-mono text-xs">
                        {t.min_area} – {t.max_area >= 99999 ? "∞" : t.max_area} cm²
                      </TableCell>
                      <TableCell className="font-semibold tabular-nums">
                        {t.min_font_height_mm.toFixed(1)} mm
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
