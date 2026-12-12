"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  Upload,
  Camera,
  RotateCw,
  ScanLine,
  FileDown,
  Lock,
  Sparkles,
  X,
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
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Progress } from "@/components/ui/progress";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { StatusBadge } from "@/components/compliance/status-badge";
import { OcrEvidenceViewer } from "@/components/compliance/ocr-evidence-viewer";
import { RuleBreakdown } from "@/components/compliance/rule-breakdown";
import { ErrorBanner } from "@/components/layout/feedback-states";
import { INDIA_GEOGRAPHY, INDIAN_STATES } from "@/lib/india-geography";
import {
  ApiError,
  fetchAuthorizedBlobUrl,
  getPresets,
  resolveApiAssetUrl,
  scanPackage,
} from "@/services/api";
import { useAuth } from "@/hooks/use-auth";
import type {
  CommodityCategory,
  PackagingPreset,
  ScanResult,
} from "@/types/panoptes";

const ALLOWED_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);
const MAX_FILE_BYTES = 10 * 1024 * 1024;

export function ScannerWorkspace() {
  const searchParams = useSearchParams();
  const presetParam = searchParams.get("preset");
  const { user } = useAuth();

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [category, setCategory] = useState<CommodityCategory>("FOOD");
  const [surfaceArea, setSurfaceArea] = useState("120");
  const [stateOverride, setStateOverride] = useState<string | null>(null);
  const [districtOverride, setDistrictOverride] = useState<string | null>(null);
  const stateName =
    stateOverride ??
    (user?.state && INDIA_GEOGRAPHY[user.state] ? user.state : "Tamil Nadu");
  const availableDistricts = INDIA_GEOGRAPHY[stateName] ?? ["General Division"];
  const district =
    districtOverride && availableDistricts.includes(districtOverride)
      ? districtOverride
      : user?.district && availableDistricts.includes(user.district)
      ? user.district
      : availableDistricts[0];
  const [pincode, setPincode] = useState("110001");
  const [presets, setPresets] = useState<PackagingPreset[]>([]);

  const [scanning, setScanning] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ScanResult | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    let active = true;
    getPresets()
      .then((data) => {
        if (active) setPresets(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
  }, []);

  useEffect(() => {
    return () => {
      stopCamera();
      if (previewUrl && previewUrl.startsWith("blob:")) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl, stopCamera]);

  const validateAndAttachFile = useCallback((candidate: File) => {
    setError(null);
    if (!ALLOWED_TYPES.has(candidate.type)) {
      setError("Unsupported file format. Upload a PNG, JPG, or WEBP image.");
      return;
    }
    if (candidate.size > MAX_FILE_BYTES) {
      setError("Image exceeds the 10 MB upload limit. Please compress or crop it.");
      return;
    }
    setFile(candidate);
    setResult(null);
    setPreviewUrl((prev) => {
      if (prev && prev.startsWith("blob:")) URL.revokeObjectURL(prev);
      return URL.createObjectURL(candidate);
    });
  }, []);

  const loadPreset = useCallback(
    async (preset: PackagingPreset) => {
      setError(null);
      setCategory(preset.category);
      setSurfaceArea(String(preset.pdp_area));
      const assetUrl = resolveApiAssetUrl(preset.image_url);
      if (!assetUrl) {
        setError("Preset asset URL is unavailable.");
        return;
      }
      try {
        const res = await fetch(assetUrl);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const blob = await res.blob();
        const presetFile = new File([blob], `${preset.id}.jpg`, {
          type: blob.type || "image/jpeg",
        });
        validateAndAttachFile(presetFile);
      } catch (err) {
        setError(
          err instanceof Error
            ? `Unable to fetch preset image: ${err.message}`
            : "Unable to load preset image."
        );
      }
    },
    [validateAndAttachFile]
  );

  useEffect(() => {
    if (!presetParam || presets.length === 0) return;
    const match = presets.find((p) => p.id === presetParam);
    if (!match) return;
    let active = true;
    Promise.resolve().then(async () => {
      if (active) await loadPreset(match);
    });
    return () => {
      active = false;
    };
  }, [presetParam, presets, loadPreset]);

  const startCamera = async () => {
    setCameraError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError("Camera access is not supported by this browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: { ideal: 1280 } },
      });
      streamRef.current = stream;
      setCameraActive(true);
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
    } catch {
      setCameraError("Camera permission denied or no camera device detected.");
    }
  };

  const captureFromCamera = () => {
    const video = videoRef.current;
    if (!video || !video.videoWidth) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const captured = new File([blob], "camera_capture.jpg", {
          type: "image/jpeg",
        });
        validateAndAttachFile(captured);
        stopCamera();
      },
      "image/jpeg",
      0.92
    );
  };

  const runInspection = async () => {
    if (!file) {
      setError("Select or capture a packaging label image first.");
      return;
    }
    const parsedArea = Number(surfaceArea);
    if (!Number.isFinite(parsedArea) || parsedArea <= 0 || parsedArea > 50000) {
      setError("Enter a valid Principal Display Panel area in cm² (1 to 50000).");
      return;
    }

    setScanning(true);
    setError(null);
    setProgress(25);
    const tick = setInterval(() => {
      setProgress((p) => (p < 85 ? p + 10 : p));
    }, 600);

    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("category", category);
      fd.append("surface_area", String(parsedArea));
      fd.append("state", stateName);
      fd.append("district", district);
      fd.append("pincode", pincode || "110001");
      if (user) {
        fd.append("user_role", user.role);
        fd.append("user_identifier", user.username);
      }

      const scanRes = await scanPackage(fd);
      setProgress(100);
      setResult(scanRes);
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
        setError(
          "Authentication required to submit and persist inspections. Please sign in first."
        );
      } else {
        setError(err instanceof Error ? err.message : "Inspection failed.");
      }
    } finally {
      clearInterval(tick);
      setScanning(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!result?.report_pdf_url) return;
    setDownloadingPdf(true);
    try {
      const blobUrl = await fetchAuthorizedBlobUrl(result.report_pdf_url);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = `${result.case_id}.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(blobUrl), 5000);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to download evidence PDF."
      );
    } finally {
      setDownloadingPdf(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            New Package Label Inspection
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Upload or capture a packaged commodity label for EasyOCR extraction and
            deterministic PCR 2011 rule screening.
          </p>
        </div>
        {result && (
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={handleDownloadPdf}
              disabled={downloadingPdf}
            >
              <FileDown className="mr-1.5 h-4 w-4" />
              {downloadingPdf ? "Downloading..." : "Evidence PDF"}
            </Button>
            <Button asChild size="sm">
              <Link href={`/reports/${result.inspection_id}`}>
                Open Full Report
              </Link>
            </Button>
          </div>
        )}
      </div>

      {!user && (
        <Alert>
          <Lock className="h-4 w-4" />
          <AlertTitle>Sign in required for saving inspections</AlertTitle>
          <AlertDescription className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <span>
              Inspection submissions are tied to an authenticated citizen or inspector
              session so uploaded images and reports stay private.
            </span>
            <Button asChild size="sm" variant="default" className="shrink-0">
              <Link href="/login">Sign In</Link>
            </Button>
          </AlertDescription>
        </Alert>
      )}

      {error && (
        <ErrorBanner
          title="Inspection issue"
          message={error}
          onRetry={file ? runInspection : undefined}
        />
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Capture & Upload */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle className="text-base">1. Package Label Image</CardTitle>
            <CardDescription>
              Accepted formats: PNG, JPG, WEBP up to 10 MB. Ensure declarations and
              numerals are legible.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Tabs
              defaultValue="upload"
              onValueChange={(val) => {
                if (val !== "camera") stopCamera();
              }}
            >
              <TabsList className="grid w-full grid-cols-2">
                <TabsTrigger value="upload">
                  <Upload className="mr-1.5 h-3.5 w-3.5" />
                  File Upload
                </TabsTrigger>
                <TabsTrigger value="camera">
                  <Camera className="mr-1.5 h-3.5 w-3.5" />
                  Camera Capture
                </TabsTrigger>
              </TabsList>

              <TabsContent value="upload" className="mt-4">
                <div
                  role="button"
                  tabIndex={0}
                  onClick={() => fileInputRef.current?.click()}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      fileInputRef.current?.click();
                    }
                  }}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragActive(true);
                  }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragActive(false);
                    const dropped = e.dataTransfer.files?.[0];
                    if (dropped) validateAndAttachFile(dropped);
                  }}
                  className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed bg-background p-8 text-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                    dragActive
                      ? "border-primary"
                      : "border-border hover:border-primary/70"
                  }`}
                >
                  <Upload className="mb-3 h-8 w-8 text-muted-foreground" />
                  <p className="text-sm font-medium text-foreground">
                    Drop a packaging image here, or click to browse
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    PNG, JPG, or WEBP (max 10 MB)
                  </p>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    className="hidden"
                    onChange={(e) => {
                      const picked = e.target.files?.[0];
                      if (picked) validateAndAttachFile(picked);
                    }}
                  />
                </div>
              </TabsContent>

              <TabsContent value="camera" className="mt-4 space-y-3">
                {cameraError && (
                  <Alert variant="destructive">
                    <AlertDescription>{cameraError}</AlertDescription>
                  </Alert>
                )}
                {!cameraActive ? (
                  <div className="flex flex-col items-center justify-center rounded-lg border border-dashed p-8 text-center">
                    <Camera className="mb-3 h-8 w-8 text-muted-foreground" />
                    <p className="text-sm text-muted-foreground">
                      Use your device camera to frame the Principal Display Panel.
                    </p>
                    <Button type="button" className="mt-4" onClick={startCamera}>
                      Enable Camera
                    </Button>
                  </div>
                ) : (
                  <div className="space-y-3">
                    <video
                      ref={videoRef}
                      autoPlay
                      playsInline
                      className="max-h-72 w-full rounded-lg border border-border bg-background object-contain"
                    />
                    <div className="flex gap-2">
                      <Button type="button" onClick={captureFromCamera}>
                        Capture Frame
                      </Button>
                      <Button type="button" variant="outline" onClick={stopCamera}>
                        Stop Camera
                      </Button>
                    </div>
                  </div>
                )}
              </TabsContent>
            </Tabs>

            {previewUrl && file && (
              <div className="flex items-center justify-between rounded-md border border-border bg-background px-3 py-2 text-xs">
                <span className="truncate font-medium text-foreground">
                  {file.name} ({(file.size / 1024).toFixed(1)} KB)
                </span>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setFile(null);
                    setPreviewUrl(null);
                    setResult(null);
                  }}
                >
                  <X className="h-3.5 w-3.5" />
                  <span className="sr-only">Remove file</span>
                </Button>
              </div>
            )}

            {/* Demo presets */}
            {presets.length > 0 && (
              <div className="space-y-2 pt-2">
                <div className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Load tracked sample preset</span>
                </div>
                <div className="flex flex-wrap gap-2">
                  {presets.map((preset) => (
                    <Button
                      key={preset.id}
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => void loadPreset(preset)}
                      className="h-auto py-1.5 text-xs"
                    >
                      {preset.title}
                    </Button>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Right: Package Metadata & Submit */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="text-base">2. Commodity Parameters</CardTitle>
            <CardDescription>
              Rule 7 (Table II) minimum numeral height depends on the Principal
              Display Panel surface area.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="category-select">Commodity Category</Label>
              <Select
                value={category}
                onValueChange={(v) => setCategory(v as CommodityCategory)}
              >
                <SelectTrigger id="category-select">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="FOOD">Food &amp; Packaged Groceries</SelectItem>
                  <SelectItem value="DRINKS">Beverages &amp; Drinks</SelectItem>
                  <SelectItem value="SOAP">Soaps &amp; Detergents</SelectItem>
                  <SelectItem value="COSMETICS">Cosmetics &amp; Personal Care</SelectItem>
                  <SelectItem value="ELECTRONICS">
                    Electronics &amp; Appliances
                  </SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="pdp-area">
                Principal Display Panel Area (cm²)
              </Label>
              <Input
                id="pdp-area"
                type="number"
                min={1}
                max={50000}
                step="0.5"
                value={surfaceArea}
                onChange={(e) => setSurfaceArea(e.target.value)}
              />
              <p className="text-xs text-muted-foreground">
                Table II tiers: ≤50 (1.0 mm), ≤100 (1.5 mm), ≤500 (2.5 mm), ≤2500
                (4.0 mm), &gt;2500 (6.0 mm).
              </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="state-select">State / UT</Label>
                <Select
                  value={stateName}
                  onValueChange={(st) => {
                    setStateOverride(st);
                    const list = INDIA_GEOGRAPHY[st] ?? ["General Division"];
                    setDistrictOverride(list[0]);
                  }}
                >
                  <SelectTrigger id="state-select">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent position="popper" className="max-h-72">
                    {INDIAN_STATES.map((st) => (
                      <SelectItem key={st} value={st}>
                        {st}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label htmlFor="district-select">District</Label>
                <Select value={district} onValueChange={setDistrictOverride}>
                  <SelectTrigger id="district-select">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent position="popper" className="max-h-72">
                    {(INDIA_GEOGRAPHY[stateName] ?? ["General Division"]).map(
                      (dist) => (
                        <SelectItem key={dist} value={dist}>
                          {dist}
                        </SelectItem>
                      )
                    )}
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="pincode-input">Jurisdiction PIN Code</Label>
              <Input
                id="pincode-input"
                maxLength={6}
                value={pincode}
                onChange={(e) => setPincode(e.target.value)}
              />
            </div>

            {scanning && (
              <div className="space-y-2" aria-live="polite">
                <div className="flex justify-between text-xs text-muted-foreground">
                  <span>Running EasyOCR &amp; PCR 2011 checks...</span>
                  <span>{progress}%</span>
                </div>
                <Progress value={progress} />
              </div>
            )}

            <Button
              type="button"
              className="w-full"
              size="lg"
              disabled={!file || scanning}
              onClick={runInspection}
            >
              {scanning ? (
                <>
                  <RotateCw className="mr-2 h-4 w-4 animate-spin" />
                  Inspecting Package...
                </>
              ) : (
                <>
                  <ScanLine className="mr-2 h-4 w-4" />
                  Run Compliance Inspection
                </>
              )}
            </Button>
          </CardContent>
        </Card>
      </div>

      {/* Inline Preview before scan */}
      {previewUrl && !result && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Selected Label Preview</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex justify-center rounded-lg border border-border bg-background p-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={previewUrl}
                alt="Selected package label preview"
                className="max-h-80 w-auto rounded object-contain"
              />
            </div>
          </CardContent>
        </Card>
      )}

      {/* Results: OCR Evidence + Rule Breakdown */}
      {result && (
        <div className="space-y-6 pt-2">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
            <div className="flex items-center gap-3">
              <h2 className="text-xl font-semibold text-foreground">
                Inspection Results
              </h2>
              <StatusBadge status={result.compliance_status} />
            </div>
            <div className="text-xs font-mono text-muted-foreground">
              SHA-256: {result.evidence_sha256.slice(0, 20)}...
            </div>
          </div>

          <OcrEvidenceViewer
            imageSrc={previewUrl}
            extractedText={result.extracted_text}
            detections={result.detections}
            symbols={result.symbols}
            complianceStatus={result.compliance_status}
          />

          <RuleBreakdown
            caseId={result.case_id}
            complianceStatus={result.compliance_status}
            totalViolations={result.total_violations}
            rules={result.rules}
            senderId={user?.username ?? "PANOPTES_USER"}
          />
        </div>
      )}
    </div>
  );
}
