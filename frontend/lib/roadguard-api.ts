export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type ConditionLabel = "Good" | "Moderate" | "Poor";
export type DamageClassCode = "D00" | "D10" | "D20" | "D40";

export interface DetectionItem {
  frame_index: number;
  class_id: number;
  class_code: string;
  class_name: string;
  confidence: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  box_area: number;
  weight: number;
  color?: string;
}

export interface ClassDistItem {
  class_code: DamageClassCode | string;
  class_name: string;
  weight: number;
  color: string;
  count: number;
  avg_confidence: number;
}

export interface PerClassValidation {
  class_id: number;
  class_code: string;
  precision: number;
  recall: number;
  f1: number;
  map50: number;
  map50_95: number;
}

export interface TrendInspection {
  id: number;
  inspection_code: string;
  created_at: string;
  source_filename: string;
  source_type: string;
  condition_score: number;
  condition_label: ConditionLabel;
  total_detections: number;
  damage_burden: number;
  class_counts: Record<string, number>;
}

export interface InspectionRecord {
  id: number;
  inspection_code: string;
  created_at: string;
  source_type: "image" | "video" | string;
  source_filename: string;
  image_width: number;
  image_height: number;
  frames_processed: number;
  total_detections: number;
  damage_burden: number;
  condition_score: number;
  condition_label: ConditionLabel;
  priority_level: string;
  latitude: number | null;
  longitude: number | null;
  gps_source: string;
  location_label: string | null;
  annotated_image_path: string | null;
  report_pdf_path: string | null;
  model_weights: string | null;
  notes: string | null;
  annotated_image_url: string | null;
  annotated_video_url: string | null;
  report_pdf_url: string;
  class_counts?: Record<string, number>;
  detections?: DetectionItem[];
  assessment?: {
    damage_burden: number;
    condition_score: number;
    condition_label: ConditionLabel;
    priority_level: string;
    calibration_k: number;
    class_summary: {
      class_code: string;
      class_name: string;
      weight: number;
      count: number;
      avg_confidence: number;
      area_pct: number;
      weighted_contribution_pct: number;
    }[];
    formula_explanation: string;
  };
}

export interface DashboardResponse {
  app: {
    name: string;
    subtitle: string;
    disclaimer: string;
  };
  kpis: {
    total_inspections: number;
    total_detections: number;
    avg_condition_score: number;
    geotagged_count: number;
    condition_counts: Record<ConditionLabel, number>;
    engine_ready: boolean;
    engine_status: string;
    load_error: string | null;
    map50: number;
    map50_95: number;
    precision: number;
    recall: number;
    f1_score: number;
  };
  model: {
    architecture: string;
    weights_file: string;
    weights_size_mb: number | null;
    evaluated_at: string | null;
    dataset: {
      name?: string;
      train_images?: number;
      val_images?: number;
    };
    per_class: PerClassValidation[];
    default_conf: number;
    default_iou: number;
  };
  scoring: {
    calibration_k: number;
    calibrated: boolean;
    thresholds: { good_min: number; moderate_min: number };
    calibration_stats: {
      samples_evaluated?: number;
      samples_with_detections?: number;
      median_burden_positive?: number;
      p75_burden_positive?: number;
      calibrated_k?: number;
    };
  };
  class_distribution: ClassDistItem[];
  trend: TrendInspection[];
  recent_inspections: InspectionRecord[];
  gps: {
    default_center?: { lat: number; lon: number; label: string };
    presets?: Record<string, [number, number]>;
  };
}

export interface DetectResponse {
  inspection_id: number | null;
  inspection_code: string;
  source_type: "image" | "video";
  source_filename: string;
  image_width: number;
  image_height: number;
  frames_processed: number;
  total_video_frames?: number;
  fps?: number;
  inference_ms: number;
  detections: DetectionItem[];
  assessment: {
    damage_burden: number;
    condition_score: number;
    condition_label: ConditionLabel;
    priority_level: string;
    calibration_k: number;
    total_detections: number;
    class_summary: {
      class_code: string;
      class_name: string;
      weight: number;
      count: number;
      avg_confidence: number;
      area_pct: number;
      weighted_contribution_pct: number;
    }[];
    formula_explanation: string;
    disclaimer: string;
  };
  gps: {
    found: boolean;
    latitude: number | null;
    longitude: number | null;
    gps_source: string;
    location_label: string | null;
    exif_message: string;
  };
  annotated_image_data_url: string | null;
  annotated_image_url: string | null;
  annotated_video_url: string | null;
  keyframes: { frame_index: number; detections: number; image_data_url: string }[];
  report_pdf_url: string | null;
  warnings: string[];
  record: InspectionRecord | null;
}

export function resolveApiUrl(path: string | null | undefined): string {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://") || path.startsWith("data:")) {
    return path;
  }
  return `${API_BASE}${path.startsWith("/") ? "" : "/"}${path}`;
}

export async function fetchDashboard(): Promise<DashboardResponse> {
  const res = await fetch(`${API_BASE}/api/dashboard`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Dashboard request failed (${res.status})`);
  return res.json();
}

export async function fetchInspections(params?: {
  condition?: string;
  source_type?: string;
  search?: string;
  geotagged_only?: boolean;
}): Promise<{ total: number; inspections: InspectionRecord[]; geotagged: InspectionRecord[] }> {
  const qs = new URLSearchParams();
  if (params?.condition) qs.set("condition", params.condition);
  if (params?.source_type) qs.set("source_type", params.source_type);
  if (params?.search) qs.set("search", params.search);
  if (params?.geotagged_only) qs.set("geotagged_only", "true");
  const res = await fetch(`${API_BASE}/api/inspections?${qs.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Inspections request failed (${res.status})`);
  return res.json();
}

export async function fetchInspectionDetail(id: number): Promise<InspectionRecord> {
  const res = await fetch(`${API_BASE}/api/inspections/${id}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Inspection ${id} not found`);
  return res.json();
}

export async function deleteInspectionRecord(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/api/inspections/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`Failed to delete inspection ${id}`);
}

export async function runDetection(formData: FormData): Promise<DetectResponse> {
  const res = await fetch(`${API_BASE}/api/detect`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    let detail = `Detection failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      /* ignore JSON parse error */
    }
    throw new Error(detail);
  }
  return res.json();
}
