# ROADGUARD AI — Project Report Outline & Technical Documentation

**Title:** ROADGUARD AI — AI-Powered Road Damage Detection & Infrastructure Monitoring System  
**Student:** B.Tech Information Technology (5th Semester)  
**Institution:** Maharaja Agrasen Institute of Technology (MAIT), Delhi  
**Submission Date:** December 2026

---

## Abstract
Urban and highway road networks require periodic surface inspection to identify cracks, fatigue deterioration, and potholes before they cause accidents or structural failure. Traditional manual inspections are slow, inconsistent, and difficult to digitize into actionable geospatial records. **ROADGUARD AI** presents an academic end-to-end computer vision prototype combining a fine-tuned **YOLOv8n** object detection model (trained on the RDD2022 India dataset across classes `D00`, `D10`, `D20`, `D40`), an explainable weighted-area visual **Condition Scoring Engine**, **EXIF/Folium GIS mapping**, a relational **SQLite** database powering live **Plotly** analytics, and automated **ReportLab PDF** inspection reporting inside a multi-page **Streamlit** application.

---

## Chapter 1: Introduction & Problem Statement
1. **Background:** Safety hazards, vehicle wear, and delayed maintenance caused by road distress.
2. **Limitations of Manual Surveys:** High labor cost, inconsistent severity judgment, lack of structured digital history or automated reporting.
3. **Objectives:**
   - Automate visual defect localization & classification (`D00`, `D10`, `D20`, `D40`) on images and frame-sampled videos.
   - Compute a calibrated `0–100` visual screening score and priority tier (`Good`, `Moderate`, `Poor`).
   - Extract EXIF GPS coordinates (or fall back to manual/preset tags) and render interactive Folium maps.
   - Store inspection telemetry in SQLite and generate branded PDF inspection reports.
4. **Scope Disclaimer:** Academic visual screening prototype; not a substitute for certified civil-engineering NDT/IRI surveys.

---

## Chapter 2: Literature Review & Reference Project Study
- **Object Detection Evolution:** R-CNN family vs. single-stage YOLO detectors; suitability of YOLOv8n (Nano, ~3M parameters) for lightweight local CPU/MPS inference.
- **RDD2022 Benchmark:** Crowdsensing multi-country road damage dataset (Arya et al., CC BY 4.0) capturing camera-angle road distress under realistic Indian lighting, shadows, and pavement textures.
- **Reference Capstone Analysis:** Learned modular UI design, data validation hygiene, live metrics presentation, and end-to-end demo polish from the reference `PJ1` capstone framework while engineering a distinct computer-vision/GIS pipeline.

---

## Chapter 3: System Architecture & Engineering Design
- See [ARCHITECTURE_AND_WORKFLOW.md](ARCHITECTURE_AND_WORKFLOW.md) for Mermaid diagrams.
- **Decoupled Module Structure:**
  - `training/` (Offline data ingestion, VOC-to-YOLO conversion, YOLOv8n fine-tuning, evaluation & `K` calibration).
  - `core/` (Pure inference, preprocessing, scoring math, EXIF GPS extraction, video frame sampler, ReportLab PDF builder).
  - `database/` (Normalized `inspections` and `detections` SQLite tables with foreign-key cascading deletes and live SQL aggregations).
  - `pages/` + `app.py` (6-page Streamlit multipage dashboard with consistent dark-navy hero banner and validation guards).

---

## Chapter 4: Dataset Engineering & Model Training
1. **Data Acquisition:** Streamed `RDD2022/India.zip` (502.31 MB) from Figshare via HTTP Range (`remotezip`).
2. **VOC XML Inspection Findings:**
   - Total India training images inspected: `7,706` (`0` missing XMLs).
   - Target-positive images: `3,223`; negative/non-target images: `4,483`.
   - Non-target labels present in XML (`D44`: 1,062, `D01`: 179, `D43`: 57, `D11`: 45, `D50`: 28, `D0w0`: 1) were excluded when converting to YOLO target classes.
   - Target label distribution: `D40` (`3,187`), `D20` (`2,021`), `D00` (`1,555`), `D10` (`68`).
3. **Balanced Split:** `3,223` positive + `483` negative (15% ratio) = `3,706` total images -> `2,965` train / `741` validation.
4. **Training Hyperparameters:** YOLOv8n pretrained COCO initialization, `imgsz=640`, `batch=16`, `epochs=25`, `patience=10`, `AdamW`, trained locally on Apple Silicon M4 (`mps`).

---

## Chapter 5: Model Evaluation & Scorer Calibration
All metrics below were directly measured on the `898` unseen merged validation images (`1,642` annotated boxes) using `training/evaluate.py` and persisted in `models/model_config.yaml` (`evaluated_at: 2026-12-03 08:51:03 UTC`):

### Overall Validation Performance (`YOLOv8n`, 25 RDD2022 base epochs + 12 merged fine-tuning epochs, `imgsz=640`, `mps`)
- **Dataset:** `RDD2022 India + Kaggle Annotated Potholes` (`3,593` train / `898` val; includes `+1,739` close-up `D40` pothole boxes + `120` verified clean close-up negatives)
- **Weights:** `models/best.pt` (`6.19 MB`)
- **Precision:** `0.4072`
- **Recall:** `0.3507`
- **F1-Score:** `0.3768`
- **mAP@50:** `0.3622`
- **mAP@50-95:** `0.1674`

### Per-Class Breakdown
| Class | Damage Type | Precision | Recall | F1-Score | mAP@50 | mAP@50-95 |
|:---:|---|---:|---:|---:|---:|---:|
| `D00` | Longitudinal Crack | `0.4607` | `0.2852` | `0.3523` | `0.2857` | `0.1147` |
| `D10` | Transverse Crack | `0.0000` | `0.0000` | `0.0000` | `0.0266` | `0.0046` |
| `D20` | Alligator Crack | `0.5947` | `0.6169` | `0.6056` | `0.6094` | `0.2884` |
| `D40` | Pothole | `0.5732` | `0.5005` | `0.5344` | `0.5271` | `0.2619` |

> **Domain Generalization & Imbalance Notes:** Merging close-up annotated potholes improved `D40` mAP@50 from `0.4209` to `0.5271` (and enabled `0.958` confidence detection on close-up water-filled potholes previously missed) while also lifting `D20` (`mAP@50 = 0.6094`). `D10` (Transverse Crack) had only `68` training/val instances across all `7,706` raw India images (`17` val instances), leading to `0.0000` recall at standard confidence thresholds.

- **Evaluation Plots (`assets/eval/`):** `confusion_matrix.png`, `confusion_matrix_normalized.png`, `PR_curve.png`, `F1_curve.png`, and `results.png`.
- **Condition Scorer Calibration (`300` validation images, `214` positive detections):**
  - Median Positive Burden `B`: `0.290712`
  - 75th Percentile Positive Burden `B`: `0.544606`
  - 90th Percentile Positive Burden `B`: `0.734005`
  - **Calibrated `K`:** `101.0` (automatically written to `config.yaml` and `models/model_config.yaml`).

---

## Chapter 6: Testing, Live Verification & Screenshots
- **Automated Test Suite (`pytest`):** Unit and integration tests covering SQLite CRUD & cascade delete, missing/corrupt EXIF GPS handling, upload size/extension validation, scorer formula & clamping, ReportLab PDF creation, video frame sampling, and live `models/best.pt` inference.
- **UI Screenshots (`docs/screenshots/`):** Verified captures of Home, Image/Video Detection, Live Analytics Dashboard, Folium Damage Map, Condition Methodology Explorer, and Reports History.

---

## Chapter 7: Limitations, Future Scope & Conclusion
- **Limitations:** Class imbalance on `D10`, absence of depth/IRI/subsurface metrics, camera-level EXIF coordinates, and un-tracked multi-frame detections in long videos.
- **Future Work:** Multi-country RDD2022 fine-tuning + `D10` augmentation, ByteTrack/BoT-SORT defect deduplication in video surveys, GPX telemetry parsing, and PostGIS cloud deployment.
- **Conclusion:** Delivers an authentic, tested, end-to-end academic prototype demonstrating practical AI integration for civic infrastructure screening.
