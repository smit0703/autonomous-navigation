#!/usr/bin/env python3
"""
YOLOv8 Object Detector — Perception Module
"""

import cv2
import numpy as np
from ultralytics import YOLO


class ObjectDetector:
    """Real-time object detection using YOLOv8."""

    def __init__(self, model_path: str = "models/yolov8n.pt", conf_threshold: float = 0.5):
        self.model = YOLO(model_path)
        self.conf  = conf_threshold
        self.colors = np.random.randint(0, 255, size=(len(self.model.names), 3), dtype=np.uint8)

    def detect(self, frame: np.ndarray) -> list:
        """
        Run detection on a single frame.
        Returns list of dicts: {label, confidence, bbox, center}
        """
        results = self.model(frame, conf=self.conf, verbose=False)
        detections = []

        for r in results:
            for box in r.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                cls_id = int(box.cls[0])
                detections.append({
                    'label'     : self.model.names[cls_id],
                    'confidence': round(float(box.conf[0]), 3),
                    'bbox'      : (x1, y1, x2, y2),
                    'center'    : ((x1 + x2) // 2, (y1 + y2) // 2),
                })
        return detections

    def draw(self, frame: np.ndarray, detections: list) -> np.ndarray:
        """Draw bounding boxes and labels on frame."""
        for d in detections:
            x1, y1, x2, y2 = d['bbox']
            color = self.colors[self.model.names.index(d['label'])].tolist() \
                    if d['label'] in self.model.names else (0, 255, 0)

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            label_text = f"{d['label']} {d['confidence']:.2f}"
            cv2.putText(frame, label_text, (x1, y1 - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
        return frame


# ── Quick test ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    detector = ObjectDetector()
    cap = cv2.VideoCapture(0)
    print("Running object detection — press Q to quit")

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        detections = detector.detect(frame)
        frame = detector.draw(frame, detections)

        cv2.imshow("Autonomous Robot — Object Detection", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
