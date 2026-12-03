PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS inspections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inspection_code TEXT UNIQUE NOT NULL,
    created_at TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type IN ('image', 'video')),
    source_filename TEXT NOT NULL,
    image_width INTEGER NOT NULL,
    image_height INTEGER NOT NULL,
    frames_processed INTEGER NOT NULL DEFAULT 1,
    total_detections INTEGER NOT NULL DEFAULT 0,
    damage_burden REAL NOT NULL DEFAULT 0.0,
    condition_score REAL NOT NULL DEFAULT 100.0,
    condition_label TEXT NOT NULL CHECK (condition_label IN ('Good', 'Moderate', 'Poor')),
    priority_level TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    gps_source TEXT NOT NULL DEFAULT 'none' CHECK (gps_source IN ('exif', 'manual', 'preset', 'none')),
    location_label TEXT,
    annotated_image_path TEXT,
    report_pdf_path TEXT,
    model_weights TEXT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS detections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inspection_id INTEGER NOT NULL,
    frame_index INTEGER NOT NULL DEFAULT 0,
    class_id INTEGER NOT NULL,
    class_code TEXT NOT NULL,
    class_name TEXT NOT NULL,
    confidence REAL NOT NULL,
    x1 REAL NOT NULL,
    y1 REAL NOT NULL,
    x2 REAL NOT NULL,
    y2 REAL NOT NULL,
    box_area REAL NOT NULL,
    weight REAL NOT NULL,
    FOREIGN KEY (inspection_id) REFERENCES inspections(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_inspections_created_at ON inspections(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_inspections_condition ON inspections(condition_label);
CREATE INDEX IF NOT EXISTS idx_detections_inspection_id ON detections(inspection_id);
CREATE INDEX IF NOT EXISTS idx_detections_class_code ON detections(class_code);
