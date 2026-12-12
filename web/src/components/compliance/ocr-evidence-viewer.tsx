"use client";

import { useState } from "react";
import { RotateCw, Eye, EyeOff, FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import type { DetectedSymbol, OcrDetection } from "@/types/panoptes";

interface OcrEvidenceViewerProps {
  imageSrc: string | null;
  extractedText?: string;
  detections?: OcrDetection[];
  symbols?: DetectedSymbol[];
  complianceStatus?: string;
}

export function OcrEvidenceViewer({
  imageSrc,
  extractedText,
  detections = [],
  symbols = [],
  complianceStatus = "PASS",
}: OcrEvidenceViewerProps) {
  const [rotation, setRotation] = useState(0);
  const [showBoxes, setShowBoxes] = useState(true);
  const [naturalSize, setNaturalSize] = useState<{ w: number; h: number } | null>(
    null
  );

  const rotateRight = () => setRotation((prev) => (prev + 90) % 360);

  const hasDetections = detections.length > 0;
  const hasSymbols = symbols.length > 0;
  const boxStroke =
    complianceStatus === "PASS"
      ? "var(--status-pass)"
      : complianceStatus === "REVIEW"
      ? "var(--status-review)"
      : "var(--status-fail)";

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      {/* Original Image + Optional Overlay */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-3">
          <div>
            <CardTitle className="text-base">Source Package Image</CardTitle>
            <CardDescription>
              Visual inspection canvas with API-returned OCR &amp; symbol overlays.
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            {(hasDetections || hasSymbols) && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setShowBoxes((v) => !v)}
              >
                {showBoxes ? (
                  <>
                    <EyeOff className="mr-1.5 h-3.5 w-3.5" />
                    Hide Boxes
                  </>
                ) : (
                  <>
                    <Eye className="mr-1.5 h-3.5 w-3.5" />
                    Show Boxes
                  </>
                )}
              </Button>
            )}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={rotateRight}
              aria-label="Rotate preview 90 degrees"
            >
              <RotateCw className="mr-1.5 h-3.5 w-3.5" />
              {rotation}°
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {imageSrc ? (
            <div className="relative flex min-h-[280px] items-center justify-center overflow-hidden rounded-lg border border-border bg-background p-2">
              <div
                className="relative inline-block transition-transform duration-200"
                style={{ transform: `rotate(${rotation}deg)` }}
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={imageSrc}
                  alt="Submitted commodity package label"
                  className="max-h-[420px] w-auto rounded object-contain"
                  onLoad={(e) =>
                    setNaturalSize({
                      w: e.currentTarget.naturalWidth,
                      h: e.currentTarget.naturalHeight,
                    })
                  }
                />
                {showBoxes && naturalSize && (hasDetections || hasSymbols) && (
                  <svg
                    viewBox={`0 0 ${naturalSize.w} ${naturalSize.h}`}
                    className="pointer-events-none absolute inset-0 h-full w-full"
                    preserveAspectRatio="none"
                    aria-hidden="true"
                  >
                    {detections.map((d, i) => {
                      if (!d.bbox || d.bbox.length !== 4) return null;
                      const pts = d.bbox.map((p) => `${p[0]},${p[1]}`).join(" ");
                      return (
                        <polygon
                          key={`ocr-${i}`}
                          points={pts}
                          fill="none"
                          stroke={boxStroke}
                          strokeWidth={Math.max(2, naturalSize.w / 320)}
                          opacity={0.85}
                        />
                      );
                    })}
                    {symbols.map((s, i) => {
                      if (!s.bbox || s.bbox.length !== 4) return null;
                      const pts = s.bbox.map((p) => `${p[0]},${p[1]}`).join(" ");
                      return (
                        <polygon
                          key={`sym-${i}`}
                          points={pts}
                          fill="none"
                          stroke="var(--primary)"
                          strokeWidth={Math.max(3, naturalSize.w / 260)}
                        />
                      );
                    })}
                  </svg>
                )}
              </div>
            </div>
          ) : (
            <div className="flex h-64 items-center justify-center rounded-lg border border-dashed text-sm text-muted-foreground">
              Preview unavailable for this record.
            </div>
          )}

          {hasSymbols && (
            <div className="mt-4 space-y-2">
              <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Detected Regulatory Marks ({symbols.length})
              </p>
              <div className="flex flex-wrap gap-1.5">
                {symbols.map((sym, idx) => (
                  <Badge key={idx} variant="secondary" className="text-xs">
                    {sym.name}
                    {typeof sym.confidence === "number"
                      ? ` (${Math.round(sym.confidence * 100)}%)`
                      : ""}
                  </Badge>
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Extracted OCR Tokens & Text */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <FileText className="h-4 w-4 text-muted-foreground" />
            Extracted OCR Declarations
          </CardTitle>
          <CardDescription>
            Raw text lines and confidence values returned by the OCR backend.
            OCR output is screening evidence, not a legal certification.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {hasDetections ? (
            <ScrollArea className="h-[340px] rounded-md border border-border p-3">
              <div className="space-y-2">
                {detections.map((det, idx) => (
                  <div
                    key={idx}
                    className="flex items-start justify-between gap-3 rounded-md border border-border bg-background px-3 py-2 text-sm"
                  >
                    <span className="font-mono text-xs leading-relaxed text-foreground">
                      {det.text}
                    </span>
                    {typeof det.confidence === "number" && (
                      <Badge
                        variant="outline"
                        className="shrink-0 font-mono text-[11px] tabular-nums"
                      >
                        {Math.round(det.confidence * 100)}%
                      </Badge>
                    )}
                  </div>
                ))}
              </div>
            </ScrollArea>
          ) : extractedText ? (
            <ScrollArea className="h-[340px] rounded-md border border-border bg-background p-3">
              <p className="whitespace-pre-wrap font-mono text-xs leading-relaxed text-foreground">
                {extractedText}
              </p>
            </ScrollArea>
          ) : (
            <div className="flex h-64 items-center justify-center rounded-md border border-dashed p-6 text-center text-sm text-muted-foreground">
              No legible OCR text tokens were extracted from this image. Manual
              inspection is recommended.
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
