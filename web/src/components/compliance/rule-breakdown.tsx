"use client";

import { useState } from "react";
import { Send, Scale, AlertCircle } from "lucide-react";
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
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { StatusBadge } from "@/components/compliance/status-badge";
import { dispatchNotice } from "@/services/api";
import type { ComplianceVerdict, RuleVerification } from "@/types/panoptes";

const NEXT_ACTION_BY_STATUS: Record<ComplianceVerdict, string> = {
  PASS: "No corrective action required from screening output.",
  FAIL: "Verify label artwork and correct missing or non-compliant statutory declaration.",
  REVIEW: "Perform manual physical inspection of the original package label.",
  EXEMPT: "Exemption applied based on extracted pack size or domestic commodity criteria.",
};

interface RuleBreakdownProps {
  caseId: string;
  complianceStatus: ComplianceVerdict;
  totalViolations: number;
  rules: Record<string, RuleVerification>;
  senderId?: string;
}

export function RuleBreakdown({
  caseId,
  complianceStatus,
  totalViolations,
  rules,
  senderId = "PANOPTES_USER",
}: RuleBreakdownProps) {
  const [noticeOpen, setNoticeOpen] = useState(false);
  const [recipientType, setRecipientType] = useState("LOCAL_BODY");
  const [recipientContact, setRecipientContact] = useState("enforcement@doca.gov.in");
  const [dispatching, setDispatching] = useState(false);
  const [dispatchResult, setDispatchResult] = useState<string | null>(null);
  const [dispatchError, setDispatchError] = useState<string | null>(null);

  const ruleEntries = Object.entries(rules);

  const handleDispatch = async (e: React.FormEvent) => {
    e.preventDefault();
    setDispatching(true);
    setDispatchError(null);
    try {
      const res = await dispatchNotice({
        case_id: caseId,
        sender_id: senderId,
        recipient_type: recipientType,
        recipient_contact: recipientContact,
      });
      setDispatchResult(
        `Reference ${res.reference_id} logged (${res.status}) for ${caseId}.`
      );
      setNoticeOpen(false);
    } catch (err) {
      setDispatchError(
        err instanceof Error ? err.message : "Failed to dispatch notice."
      );
    } finally {
      setDispatching(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Overall Verdict Summary */}
      <Card>
        <CardContent className="flex flex-col gap-4 pt-6 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2.5">
              <StatusBadge status={complianceStatus} />
              <span className="font-mono text-sm font-medium text-muted-foreground">
                {caseId}
              </span>
            </div>
            <h2 className="text-lg font-semibold text-foreground">
              {complianceStatus === "PASS"
                ? "All checked statutory declarations detected"
                : complianceStatus === "REVIEW"
                ? "Manual verification recommended for borderline/partial checks"
                : `${totalViolations} potential rule violation${totalViolations === 1 ? "" : "s"} flagged`}
            </h2>
            <p className="text-xs text-muted-foreground">
              Automated screening result under Legal Metrology (Packaged Commodities)
              Rules, 2011. Not a formal government certification.
            </p>
          </div>

          {complianceStatus !== "PASS" && (
            <Dialog open={noticeOpen} onOpenChange={setNoticeOpen}>
              <DialogTrigger asChild>
                <Button variant="outline" size="sm" className="shrink-0">
                  <Send className="mr-1.5 h-3.5 w-3.5" />
                  Log Escalation Notice
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Log Compliance Escalation Notice</DialogTitle>
                  <DialogDescription>
                    Generate an administrative notice reference for Case {caseId}.
                  </DialogDescription>
                </DialogHeader>
                <form onSubmit={handleDispatch} className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="recipient-type">Authority / Escalation Tier</Label>
                    <Select value={recipientType} onValueChange={setRecipientType}>
                      <SelectTrigger id="recipient-type">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="LOCAL_BODY">
                          State Legal Metrology Office
                        </SelectItem>
                        <SelectItem value="CENTRAL_DOCA">
                          Department of Consumer Affairs (Central)
                        </SelectItem>
                        <SelectItem value="MANUFACTURER_COMPLIANCE">
                          Manufacturer / Packer Compliance Desk
                        </SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="recipient-contact">Recipient Contact / Email</Label>
                    <Input
                      id="recipient-contact"
                      value={recipientContact}
                      onChange={(e) => setRecipientContact(e.target.value)}
                      required
                    />
                  </div>
                  {dispatchError && (
                    <Alert variant="destructive">
                      <AlertCircle className="h-4 w-4" />
                      <AlertDescription>{dispatchError}</AlertDescription>
                    </Alert>
                  )}
                  <DialogFooter>
                    <Button type="submit" disabled={dispatching}>
                      {dispatching ? "Submitting..." : "Generate Notice Reference"}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>
          )}
        </CardContent>
      </Card>

      {dispatchResult && (
        <Alert>
          <Scale className="h-4 w-4" />
          <AlertTitle>Notice Reference Created</AlertTitle>
          <AlertDescription>{dispatchResult}</AlertDescription>
        </Alert>
      )}

      {/* Rule-by-rule cards */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            Rule-by-Rule Verification ({ruleEntries.length} Checks)
          </CardTitle>
          <CardDescription>
            Each rule evaluates extracted declarations, visual marks, or geometry
            deterministically.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {ruleEntries.map(([key, rule]) => {
            const st = (rule.status || "FAIL") as ComplianceVerdict;
            return (
              <div
                key={key}
                className="rounded-lg border border-border bg-card p-4 transition-colors"
              >
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-sm text-foreground">
                        {rule.rule_ref || key.toUpperCase()}
                      </span>
                      <span className="text-xs font-mono text-muted-foreground">
                        ({rule.key || key})
                      </span>
                      {rule.error_code && (
                        <span className="rounded border border-border bg-background px-1.5 py-0.5 font-mono text-[11px] text-foreground">
                          {rule.error_code}
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-foreground">
                      <span className="font-medium text-muted-foreground">
                        Extracted Evidence:{" "}
                      </span>
                      {rule.detected_value ? (
                        <span className="font-mono text-xs">{rule.detected_value}</span>
                      ) : (
                        <span className="italic text-muted-foreground">
                          Not detected in OCR output
                        </span>
                      )}
                    </p>
                  </div>
                  <StatusBadge status={st} className="self-start" />
                </div>

                {rule.explanation && (
                  <p className="mt-2.5 text-sm leading-relaxed text-muted-foreground">
                    {rule.explanation}
                  </p>
                )}

                <div className="mt-3 flex flex-col gap-1 border-t border-border/60 pt-2.5 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
                  <span>
                    <strong className="text-foreground">Next Action:</strong>{" "}
                    {NEXT_ACTION_BY_STATUS[st] ?? NEXT_ACTION_BY_STATUS.REVIEW}
                  </span>
                  {rule.statutory_ref && (
                    <span className="shrink-0 font-mono text-[11px]">
                      {rule.statutory_ref}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>
    </div>
  );
}
