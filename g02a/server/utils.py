from datetime import datetime
import cv2


def process_frame(frame):
    # A1: Resize to 640x360
    resized = cv2.resize(frame, (640, 360))
    # A2: Draw timestamp
    label = datetime.now().strftime("%H:%M:%S")
    cv2.putText(resized, f"@ {label}", (12, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
    return resized


def compress_frame(frame, quality=45):
    # A3: Encode as JPEG
    encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)]
    ok, encoded = cv2.imencode(".jpg", frame, encode_param)
    # A4: Return bytes or None
    if not ok:
        return None
    return encoded.tobytes()