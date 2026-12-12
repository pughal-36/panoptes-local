"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Server, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ErrorBanner } from "@/components/layout/feedback-states";
import { getApiBaseUrl, getHealth } from "@/services/api";
import { useAuth } from "@/hooks/use-auth";
import type { HealthStatus } from "@/types/panoptes";

export default function SettingsPage() {
  const { user } = useAuth();
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const checkHealth = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getHealth();
      setHealth(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to query API health."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getHealth()
      .then((res) => {
        if (active) {
          setHealth(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Failed to query API health."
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
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Workspace &amp; API Diagnostics
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Active backend connection status, session role, and screening
            disclosures.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={checkHealth}
          disabled={loading}
        >
          <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
          Refresh Health
        </Button>
      </div>

      {error && <ErrorBanner message={error} onRetry={checkHealth} />}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Server className="h-4 w-4 text-muted-foreground" />
              Backend Gateway Status
            </CardTitle>
            <CardDescription>
              Configured API Origin:{" "}
              <code className="font-mono text-xs">{getApiBaseUrl()}</code>
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div className="flex justify-between py-1 border-b border-border/60">
              <span className="text-muted-foreground">Status</span>
              <span className="font-medium">
                {loading ? "Checking..." : health?.status ?? "Offline"}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-border/60">
              <span className="text-muted-foreground">OCR Engine</span>
              <span className="font-medium text-right">
                {health?.ocr_engine ?? "—"}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-border/60">
              <span className="text-muted-foreground">Database</span>
              <span className="font-medium">{health?.database ?? "—"}</span>
            </div>
            <div className="flex justify-between py-1">
              <span className="text-muted-foreground">Rule Version</span>
              <span className="font-medium">
                {health?.pcr_rules_version ?? "—"}
              </span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-muted-foreground" />
              Session &amp; Legal Scope
            </CardTitle>
            <CardDescription>
              Server-enforced session identity and operational boundaries.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="rounded-md border border-border bg-background p-3 text-xs space-y-1">
              <p>
                <strong>Signed-in User:</strong>{" "}
                {user ? `${user.display_name} (@${user.username})` : "Not signed in"}
              </p>
              <p>
                <strong>Assigned Role:</strong> {user ? user.role : "None"}
              </p>
              <p>
                <strong>Jurisdiction:</strong>{" "}
                {user ? `${user.district}, ${user.state}` : "—"}
              </p>
            </div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              Panoptes uses EasyOCR and OpenCV to extract candidate text and
              visual marks from packaging images, then evaluates deterministic
              PCR 2011 rules. OCR accuracy depends on lighting, perspective, and
              print quality; borderline font height or partial declarations
              trigger <strong>REVIEW REQUIRED</strong> for manual inspection.
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
