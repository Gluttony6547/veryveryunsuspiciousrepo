import json
import socket
import threading
import time
from pathlib import Path

import cv2

from utils import compress_frame, process_frame

HOST = "0.0.0.0"
PORT = 8000
CAMERA_INDEX = 0
JPEG_QUALITY = 45

ROOT_DIR = Path(__file__).resolve().parent.parent
CLIENT_DIR = ROOT_DIR / "client"


class SimpleFrameServer:
    def __init__(self, host=HOST, port=PORT, camera_index=CAMERA_INDEX, quality=JPEG_QUALITY):
        self.host = host
        self.port = port
        self.camera_index = camera_index
        self.quality = quality
        self.running = False
        self.sock = None
        self.cap = None
        self.lock = threading.Lock()
        self.frame_count = 0
        self.last_frame_size = 0
        self.start_time = time.time()

    def _open_camera(self, camera_index):
        backends = [getattr(cv2, "CAP_DSHOW", None), getattr(cv2, "CAP_MSMF", None), None]
        for backend in backends:
            cap = cv2.VideoCapture(camera_index) if backend is None else cv2.VideoCapture(camera_index, backend)
            if cap is not None and cap.isOpened():
                return cap
            if cap is not None:
                cap.release()
        return None

    def _camera_ready(self, cap, retries=15, wait_sec=0.03):
        for _ in range(retries):
            ok, frame = cap.read()
            if ok and frame is not None and getattr(frame, "size", 0) > 0:
                return True
            time.sleep(wait_sec)
        return False

    def start_camera(self):
        self.cap = self._open_camera(self.camera_index)
        if not self.cap or not self._camera_ready(self.cap):
            if self.cap:
                self.cap.release()
                self.cap = None
            raise RuntimeError(f"Failed to open camera {self.camera_index}")

    def switch_camera(self, camera_index):
        with self.lock:
            new_cap = self._open_camera(camera_index)
            if not new_cap:
                return False
            if not self._camera_ready(new_cap):
                new_cap.release()
                return False
            old_cap = self.cap
            self.cap = new_cap
            self.camera_index = camera_index
            if old_cap:
                old_cap.release()
            return True

    def get_frame(self):
        with self.lock:
            # A5: Read frame from camera
            if self.cap is None:
                return None
            ok, raw = self.cap.read()
            if not ok or raw is None:
                return None
            # A6: Process and compress
            processed = process_frame(raw)
            jpeg_bytes = compress_frame(processed, self.quality)
            if jpeg_bytes is None:
                return None
            # A7: Update stats
            self.frame_count += 1
            self.last_frame_size = len(jpeg_bytes)
            return jpeg_bytes

    def _send_response(self, client_sock, status, reason, body=b"", content_type=None):
        if body is None:
            body = b""
        if isinstance(body, str):
            body = body.encode("utf-8")
        headers = [
            f"HTTP/1.1 {status} {reason}",
            f"Content-Length: {len(body)}",
            "Connection: close",
        ]
        if content_type:
            headers.append(f"Content-Type: {content_type}")
        response = ("\r\n".join(headers) + "\r\n\r\n").encode("utf-8") + body
        client_sock.sendall(response)

    def _send_json(self, client_sock, status, payload):
        reason = "OK" if status < 400 else "Error"
        body = json.dumps(payload)
        self._send_response(client_sock, status, reason, body, content_type="application/json")

    def _serve_static(self, client_sock, filename, content_type):
        path = (CLIENT_DIR / filename).resolve()
        if not str(path).startswith(str(CLIENT_DIR.resolve())) or not path.exists():
            self._send_response(client_sock, 404, "Not Found")
            return
        body = path.read_bytes()
        self._send_response(client_sock, 200, "OK", body, content_type=content_type)

    def handle_client(self, client_sock, addr):
        try:
            request = client_sock.recv(4096).decode('utf-8', errors='ignore')
            if not request:
                return

            header_block, _, body = request.partition('\r\n\r\n')
            lines = header_block.split('\r\n')
            if not lines:
                self._send_response(client_sock, 400, "Bad Request")
                return

            first_line_parts = lines[0].split()
            if len(first_line_parts) < 2:
                self._send_response(client_sock, 400, "Bad Request")
                return

            method = first_line_parts[0].upper()
            path = first_line_parts[1].split('?', 1)[0]

            if method == 'GET':
                if path in ('/', '/index.html'):
                    self._serve_static(client_sock, "index.html", "text/html; charset=utf-8")
                elif path == '/app.js':
                    self._serve_static(client_sock, "app.js", "application/javascript; charset=utf-8")
                elif path == '/frame':
                    # A8: Get frame and respond
                    jpeg_bytes = self.get_frame()
                    if jpeg_bytes is None:
                        self._send_response(client_sock, 500, "Internal Server Error", b"Camera error")
                        return
                    # A9: Build JPEG response
                    self._send_response(client_sock, 200, "OK", jpeg_bytes,
                                        content_type="image/jpeg")
                elif path == '/stats':
                    # A10: Return stats JSON
                    self._send_json(client_sock, 200, self.stats())
                else:
                    self._send_response(client_sock, 404, "Not Found")
            elif method == 'POST' and path == '/camera':
                try:
                    payload = json.loads(body or "{}")
                    camera_index = int(payload["camera_index"])
                except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                    self._send_json(client_sock, 400, {"ok": False, "error": "invalid camera_index"})
                    return
                if self.switch_camera(camera_index):
                    self._send_json(client_sock, 200, {"ok": True, "camera_index": self.camera_index})
                else:
                    self._send_json(client_sock, 400, {"ok": False, "error": f"cannot open camera {camera_index}"})
            else:
                self._send_response(client_sock, 405, "Method Not Allowed")

        except Exception as e:
            print(f"[HTTP-SERVER] Client handler error: {e}")
        finally:
            client_sock.close()

    def run(self):
        self.start_camera()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((self.host, self.port))
        self.sock.listen(5)
        self.running = True

        print(f"[HTTP-SERVER] Listening on {self.host}:{self.port}")
        print(f"[HTTP-SERVER] Camera: {self.camera_index}, Quality: {self.quality}")

        try:
            while self.running:
                try:
                    client_sock, addr = self.sock.accept()
                    thread = threading.Thread(target=self.handle_client, args=(client_sock, addr))
                    thread.daemon = True
                    thread.start()
                except KeyboardInterrupt:
                    break
        finally:
            self.cleanup()

    def cleanup(self):
        if self.sock:
            self.sock.close()
        if self.cap:
            with self.lock:
                self.cap.release()
        self.running = False

    def stats(self):
        uptime = max(time.time() - self.start_time, 0.001)
        return {
            "uptime_sec": round(uptime, 2),
            "frames_served": self.frame_count,
            "avg_fps": round(self.frame_count / uptime, 2),
            "last_frame_size": self.last_frame_size,
            "camera_index": self.camera_index,
        }


if __name__ == "__main__":
    server = SimpleFrameServer()
    server.run()