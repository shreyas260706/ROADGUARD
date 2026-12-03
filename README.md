# ROADGUARD AI
### AI-Powered Road Damage Detection & Infrastructure Monitoring System

> **Academic Scope Notice:** ROADGUARD AI is a B.Tech IT capstone visual screening prototype developed at Maharaja Agrasen Institute of Technology (MAIT), Delhi. It is **not** a certified civil-engineering structural or road-safety assessment system.

---

## 1. Overview & Problem Statement

Manual road surface inspection is slow, labor-intensive, subjective, and lacks standardized geospatial history and reporting. **ROADGUARD AI** automates visual screening of road images and survey videos using a fine-tuned **YOLOv8n** object detector trained on Indian road imagery (**RDD2022 India**).

### Key Capabilities
- **4-Class Damage Detection (`D00`, `D10`, `D20`, `D40`)**: Image & frame-sampled video detection with bounding boxes, confidence scores, and downloadable annotated outputs (PNG + MP4).
- **Calibrated Visual Condition Scoring (`0–100`)**: Explainable weighted damage burden formula (`Good`, `Moderate`, `Poor`) mapped to maintenance priority tiers.
- **EXIF GPS & Folium GIS Mapping**: Automatic EXIF GPS coordinate extraction with preset/manual fallback, plotted on color-coded interactive Folium maps.
- **Live SQLite Analytics Dashboard**: Real-time Plotly KPIs, defect category counts, condition breakdown, and inspection score trends directly queried from `database/roadguard.db`.
- **Automated ReportLab PDF Reports**: Downloadable audit-ready inspection PDFs containing branding, timestamps, GPS metadata, condition breakdown, annotated snapshot, and detection table.

---

## 2. System Architecture

See [docs/ARCHITECTURE_AND_WORKFLOW.md](docs/ARCHITECTURE_AND_WORKFLOW.md) for full Mermaid system architecture, ML workflow, and database ER diagrams.

```text
ROADGUARD/
├── app.py                              # Main Streamlit landing & model summary page
├── config.yaml                         # Central thresholds, weights, GPS presets, paths
├── requirements.txt                    # Pinned Python dependencies
├── core/
│   ├── detector.py                     # RoadDamageDetector loading models/best.pt
│   ├── preprocessing.py                # Upload validation & EXIF-oriented BGR decoding
│   ├── condition_scorer.py             # Weighted Damage Burden B & 0-100 Condition Score
│   ├── gps_extractor.py                # EXIF GPS DMS -> decimal parser & validator
│   ├── video_processor.py              # Configurable frame-stride MP4/video processor
│   └── report_generator.py             # Automated ReportLab PDF inspection generator
├── database/
│   ├── schema.sql                      # Relational SQLite schema (inspections, detections)
│   ├── db.py                           # Connection manager & initializer
│   └── operations.py                   # CRUD, geospatial query & live analytics SQL
├── pages/
│   ├── 1_Dashboard.py                  # Live Plotly KPI & trend analytics dashboard
│   ├── 2_Detection.py                  # Image & Video detection + GPS tagging + PDF export
│   ├── 3_Condition_Assessment.py       # Scoring math, calibration stats & sensitivity explorer
│   ├── 4_Damage_Map.py                 # Interactive Folium geospatial damage map
│   └── 5_Reports_History.py            # History table, record inspection, PDF export & delete
├── training/
│   ├── prepare_rdd2022.py              # Streams India.zip & converts PASCAL VOC XML -> YOLO
│   ├── road_damage.yaml                # Ultralytics 4-class dataset config
│   ├── train.py                        # YOLOv8n training script (--resume, Apple MPS/CUDA)
│   ├── evaluate.py                     # Real validation evaluation + K calibration script
│   └── notebooks/train_roadguard_colab.ipynb
├── scripts/
│   ├── seed_samples.py                 # Populates DB with real validation sample runs
│   └── build_presentation.py           # Generates docs/ROADGUARD_AI_Presentation.pptx
├── tests/                              # Pytest unit & end-to-end pipeline suite
└── models/
    ├── best.pt                         # Final fine-tuned YOLOv8n weights
    └── model_config.yaml               # Recorded validation metrics & K calibration summary
```

---

## 3. Dataset & Annotation Conversion

- **Primary Dataset:** RDD2022 — Crowdsensing-based Road Damage Detection Dataset (India subset)
  - **Source DOI:** [https://doi.org/10.6084/m9.figshare.21431547.v1](https://doi.org/10.6084/m9.figshare.21431547.v1) (**CC BY 4.0**)
  - **Raw Inspection Findings:** `training/prepare_rdd2022.py` inspected all **7,706** India training images and PASCAL VOC XML annotations (`3,223` target-positive images, `4,483` negative/non-target images), converting into `2,965` train / `741` val images in `data/yolo_india/`.
- **Close-Up Pothole Augmentation Merge:** `training/merge_pothole_datasets.py` merged RDD2022 India with Kaggle `andrewmvd/pothole-detection` (`665` close-up PASCAL VOC XML images, `1,739` boxes mapped to `3: D40`) and `120` verified clean close-up pavement images (`Pothole=0`) from `srajanchourasia/pothole-dataset`, producing `data/yolo_merged/` (`3,593` train / `898` val images).

| Class ID | Code | Damage Type | Weight | RDD2022 India Annotations | Merged Close-Up Boxes Added |
|---:|:---:|---|---:|---:|---:|
| `0` | `D00` | Longitudinal Crack | `1` | `1,555` | `—` |
| `1` | `D10` | Transverse Crack | `2` | `68` | `—` |
| `2` | `D20` | Alligator Crack | `3` | `2,021` | `—` |
| `3` | `D40` | Pothole | `4` | `3,187` | `+1,739` |

> **Dataset Class Imbalance Note:** `D10` (Transverse Crack) has only **68** labeled instances across the RDD2022 India training set, whereas `D40` and `D20` dominate. Per-class validation metrics reflect this real-world imbalance.

---

## 4. Model Training & Validation Metrics (Measured Results)

Fine-tuned **YOLOv8n** (`models/best.pt`, `6.19 MB`) locally on Apple Silicon M4 (`mps`) across **25 base RDD2022 epochs + 12 merged fine-tuning epochs** (`imgsz=640`, `batch=16`) and evaluated on **898 unseen validation images** (`1,642` instances):

- **Overall Precision:** `0.4072` | **Recall:** `0.3507` | **F1:** `0.3768`
- **Overall mAP@50:** `0.3622` | **mAP@50-95:** `0.1674`

| Class | Damage Type | Precision | Recall | F1 | mAP@50 | mAP@50-95 |
|:---:|---|---:|---:|---:|---:|---:|
| `D00` | Longitudinal Crack | `0.4607` | `0.2852` | `0.3523` | `0.2857` | `0.1147` |
| `D10` | Transverse Crack | `0.0000` | `0.0000` | `0.0000` | `0.0266` | `0.0046` |
| `D20` | Alligator Crack | `0.5947` | `0.6169` | `0.6056` | `0.6094` | `0.2884` |
| `D40` | Pothole | `0.5732` | `0.5005` | `0.5344` | `0.5271` | `0.2619` |

Evaluation curves (`confusion_matrix_normalized.png`, `PR_curve.png`, `F1_curve.png`, `results.png`) are stored in [`assets/eval/`](assets/eval/) and [`models/model_config.yaml`](models/model_config.yaml).

---

## 5. Visual Condition Scoring Methodology

For each image (or normalized across `frames_processed` sampled video frames):

$$B = \frac{\sum_{i} (\text{weight}_i \times \text{bounding\_box\_area}_i)}{\text{image\_area} \times \text{frames\_processed}}$$

$$\text{Condition Score} = 100 - \min(100,\; K \times B)$$

- **Labels & Thresholds:** `Good` (`>= 75`), `Moderate` (`45–74.99`), `Poor` (`< 45`).
- **Calibrated `K`:** `101.0` (calibrated by `training/evaluate.py` across `300` validation images where `214` positive detections yielded median burden `0.290712` and 75th-percentile burden `0.544606`), persisted to `config.yaml` and `models/model_config.yaml`.

---

## 6. Setup & Local Execution Guide

### Prerequisites
- Python 3.12+ (recommended virtualenv `.venv`)
- Apple Silicon MPS / NVIDIA CUDA GPU / CPU

### Installation
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Run the Streamlit Application
```bash
streamlit run app.py
```

### Reproduce Dataset Prep, Training & Evaluation (Optional)
```bash
# 1. Stream RDD2022 India & convert VOC XML -> YOLO
python training/prepare_rdd2022.py

# 2. Fine-tune YOLOv8n locally (Apple MPS example)
python training/train.py --epochs 25 --imgsz 640 --batch 16 --device mps

# 3. Validate weights, copy evaluation plots, and calibrate K
python training/evaluate.py --device mps
```

### Run Automated Tests
```bash
python -m pytest -v
```

### Hugging Face Spaces Deployment Note
This repository includes a standard Streamlit entrypoint (`app.py`), `requirements.txt`, and `models/best.pt`. To deploy on Hugging Face Spaces (Streamlit SDK), configure persistent SQLite storage or pre-seed via `scripts/seed_samples.py` on startup and keep `models/best.pt` tracked (via Git LFS).

---

## 7. Known Limitations
1. Monocular 2D bounding boxes approximate visible damage area only — they cannot measure pothole depth, International Roughness Index (IRI), or subsurface structural integrity.
2. EXIF GPS reflects the **camera capture position**, not the exact surveyed location of individual detected defects in the frame.
3. Video processing currently accepts manual/preset inspection coordinates rather than parsing GPX/NMEA dashcam streams.
4. Severe `D10` under-representation in RDD2022 India reduces `D10` recall compared to `D40` and `D20`.
