export type ComplianceVerdict = "PASS" | "FAIL" | "REVIEW" | "EXEMPT";

export type CommodityCategory =
  | "FOOD"
  | "DRINKS"
  | "SOAP"
  | "COSMETICS"
  | "ELECTRONICS";

export type UserRole = "CITIZEN" | "INSPECTOR";

export interface RuleVerification {
  key: string;
  rule_ref: string;
  status: ComplianceVerdict;
  detected_value: string | null;
  error_code: string | null;
  explanation: string;
  statutory_ref?: string;
  penalty_clause?: string;
  parsed_kg?: number;
  net_grams?: number;
}

export interface DetectedSymbol {
  name: string;
  type: string;
  status: string;
  confidence: number;
  bbox: number[][];
}

export interface OcrDetection {
  text: string;
  confidence: number;
  bbox: number[][];
}

export interface ScanResult {
  inspection_id: number;
  case_id: string;
  user_role: string;
  user_identifier: string;
  brand: string;
  category: string;
  area?: number;
  state?: string;
  district?: string;
  pincode?: string;
  timestamp: string;
  image_url: string;
  report_pdf_url: string;
  evidence_sha256: string;
  evidence_standard: string;
  is_compliant: boolean;
  compliance_status: ComplianceVerdict;
  total_violations: number;
  extracted_text?: string;
  rules: Record<string, RuleVerification>;
  symbols: DetectedSymbol[];
  detections: OcrDetection[];
}

export interface InspectionSummary {
  id: number;
  caseId: string;
  userRole: string;
  userIdentifier: string;
  time: string;
  timestamp?: string | null;
  brand: string;
  category: string;
  area: number;
  state?: string;
  district?: string;
  pincode?: string;
  location: string;
  status: ComplianceVerdict;
  is_compliant?: boolean;
  total_violations?: number;
  violations: string;
  evidence_sha256?: string | null;
  pdf_url: string;
}

export interface InspectionDetail extends InspectionSummary {
  image_url: string;
  extracted_text: string;
  rules: Record<string, RuleVerification>;
  symbols: DetectedSymbol[];
  evidence_standard: string;
}

export interface StatutoryRuleReference {
  id: number;
  key: string;
  rule_reference: string;
  title: string;
  description: string;
  is_mandatory: boolean;
  category: string;
  error_code: string;
  penalty: string;
}

export interface FontThreshold {
  min_area: number;
  max_area: number;
  min_font_height_mm: number;
  reference: string;
}

export interface RulesResponse {
  rules: StatutoryRuleReference[];
  thresholds: FontThreshold[];
}

export interface PackagingPreset {
  id: string;
  title: string;
  category: CommodityCategory;
  pdp_area: number;
  expected_verdict: ComplianceVerdict;
  highlight: string;
  image_url: string;
}

export interface HealthStatus {
  status: string;
  node_id?: string;
  service?: string;
  authority?: string;
  statutory_act?: string;
  pcr_rules_version?: string;
  evidence_standard?: string;
  ocr_engine?: string;
  database?: string;
  timestamp: string;
}

export interface AuthUser {
  id: number;
  username: string;
  display_name: string;
  role: UserRole;
  state: string;
  district: string;
}
