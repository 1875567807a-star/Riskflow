from pathlib import Path

import cv2

from .yolo_service import YoloDetectionService


def detect_video_by_sampling(
    video_path: Path,
    yolo_service: YoloDetectionService,
    sample_fps: int = 2,
    detection_callback=None,
    review_callback=None,
) -> dict:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return {
            "duration": 0.0,
            "fps": 0.0,
            "width": 0,
            "height": 0,
            "sample_fps": sample_fps,
            "frame_events": [],
            "all_detections": [],
        }

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = float(frame_count / fps) if fps > 0 else 0.0

    interval = max(int(round(fps / sample_fps)), 1)
    frame_index = 0
    frame_events: list[dict] = []
    all_detections: list[dict] = []

    while True:
        success, frame = cap.read()
        if not success:
            break
        if frame_index % interval == 0:
            if detection_callback is not None:
                detections = detection_callback(frame, frame_index, fps) or []
            else:
                detections = yolo_service.detect_frame(frame)
                if detections and review_callback is not None:
                    detections = review_callback(frame, detections, frame_index, fps) or detections
            timestamp = round(frame_index / fps, 2) if fps > 0 else 0.0
            if detections:
                frame_events.append(
                    {
                        "frame_index": frame_index,
                        "timestamp": timestamp,
                        "hazards": detections,
                    }
                )
                all_detections.extend(detections)
        frame_index += 1

    cap.release()
    return {
        "duration": round(duration, 2),
        "fps": round(float(fps), 2),
        "width": width,
        "height": height,
        "sample_fps": sample_fps,
        "frame_events": frame_events,
        "all_detections": all_detections,
    }
