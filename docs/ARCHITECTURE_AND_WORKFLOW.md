# ROADGUARD AI — System Architecture & Project Workflow

## 1. System Architecture Diagram

```mermaid
flowchart TD
    U[User / Road Inspector] --> UI[Streamlit Multi-Page App]
    UI --> VAL[Input Validation & Preprocessing<br/>core/preprocessing.py]

    VAL -->|Image| DET[YOLOv8n Detection Engine<br/>core/detector.py]
    VAL -->|Video| VID[Frame-Strided Video Processor<br/>core/video_processor.py]
    VID --> DET
    VAL -->|Raw Image Bytes| GPS[EXIF GPS Extractor & Manual Fallback<br/>core/gps_extractor.py]

    DET -->|Bounding Boxes, Classes, Confidence| SCORE[Visual Road Condition Scorer<br/>core/condition_scorer.py]
    SCORE -->|Score 0-100, Burden B, Label, Priority| DB[(SQLite Database<br/>database/roadguard.db)]
    GPS -->|Lat, Lon, Source| DB
    DET -->|Annotated PNG / Keyframes| DB

    DB --> DASH[1_Dashboard.py<br/>Plotly Live Analytics]
    DB --> MAP[4_Damage_Map.py<br/>Folium Interactive Map]
    DB --> HIST[5_Reports_History.py<br/>History CRUD]
    DB --> PDF[ReportLab PDF Generator<br/>core/report_generator.py]
    PDF --> HIST
```

## 2. Project & ML Pipeline Workflow

```mermaid
flowchart LR
    A[RDD2022 India Subset<br/>Figshare CC BY 4.0] --> B[VOC XML Inspection &<br/>YOLO Conversion<br/>prepare_rdd2022.py]
    B --> C[Train / Val Split<br/>D00, D10, D20, D40]
    C --> D[Fine-Tune YOLOv8n<br/>train.py on Apple MPS]
    D --> E[Validation Metrics &<br/>Scorer K Calibration<br/>evaluate.py]
    E --> F[models/best.pt &<br/>models/model_config.yaml]
    F --> G[ROADGUARD AI<br/>Streamlit Application]
```

## 3. Database Entity-Relationship Diagram

```mermaid
erDiagram
    INSPECTIONS ||--o{ DETECTIONS : contains
    INSPECTIONS {
        int id PK
        text inspection_code UK
        text created_at
        text source_type
        text source_filename
        int image_width
        int image_height
        int frames_processed
        int total_detections
        real damage_burden
        real condition_score
        text condition_label
        text priority_level
        real latitude
        real longitude
        text gps_source
        text location_label
        text annotated_image_path
        text report_pdf_path
        text model_weights
        text notes
    }
    DETECTIONS {
        int id PK
        int inspection_id FK
        int frame_index
        int class_id
        text class_code
        text class_name
        real confidence
        real x1
        real y1
        real x2
        real y2
        real box_area
        real weight
    }
```
