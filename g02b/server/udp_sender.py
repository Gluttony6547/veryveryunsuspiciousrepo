import socket
import struct
import time
import urllib.request

UDP_IP = "127.0.0.1"
UDP_PORT = 5005
HTTP_FRAME_URL = "http://127.0.0.1:8000/frame"

HEADER_FORMAT = "!IHHH"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
MAX_PACKET_SIZE = 1200
MAX_PAYLOAD_SIZE = MAX_PACKET_SIZE - HEADER_SIZE
TARGET_FPS = 8
MAX_FRAME_BYTES = 100_000


def fetch_frame():
    # B8: Fetch JPEG from HTTP with timeout
    try:
        with urllib.request.urlopen(HTTP_FRAME_URL, timeout=2) as resp:
            # B9: Validate status and size
            if resp.status != 200:
                return None
            data = resp.read(MAX_FRAME_BYTES + 1)
            if len(data) == 0 or len(data) > MAX_FRAME_BYTES:
                return None
            return data
    except Exception:
        return None


def chunk_data(data, chunk_size):
    # B10: Split into chunks
    return [data[i:i + chunk_size] for i in range(0, len(data), chunk_size)]


def send_frame(sock, frame_id, frame_bytes):
    chunks = chunk_data(frame_bytes, MAX_PAYLOAD_SIZE)
    total_chunks = len(chunks)
    total_sent = 0

    for chunk_id, payload in enumerate(chunks):
        # B11: Pack header
        header = struct.pack(HEADER_FORMAT, frame_id, chunk_id, total_chunks, len(payload))
        packet = header + payload
        # B12: Send UDP packet
        sock.sendto(packet, (UDP_IP, UDP_PORT))
        total_sent += len(packet)
        # B13: Pacing delay to reduce burst loss
        time.sleep(0.001)

    return total_sent


def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    frame_id = 0
    sent_frames = 0
    sent_bytes = 0
    stat_start = time.time()
    frame_time = 1.0 / TARGET_FPS

    print(f"[UDP-SENDER] Sending to {UDP_IP}:{UDP_PORT}")
    print(f"[UDP-SENDER] Source: {HTTP_FRAME_URL}")
    print(f"[UDP-SENDER] Target FPS: {TARGET_FPS}")

    next_frame_time = time.time()

    while True:
        now = time.time()
        if now < next_frame_time:
            time.sleep(next_frame_time - now)
            now = time.time()

        frame_bytes = fetch_frame()
        if frame_bytes is None:
            time.sleep(0.05)
            continue

        # B14: Send frame, update counters
        bytes_sent = send_frame(sock, frame_id, frame_bytes)
        sent_frames += 1
        sent_bytes += bytes_sent
        frame_id = (frame_id + 1) & 0xFFFFFFFF

        now = time.time()
        if now - stat_start >= 1.0:
            elapsed = now - stat_start
            fps = sent_frames / elapsed
            throughput_kbps = (sent_bytes * 8) / (elapsed * 1000)
            print(f"[UDP-SENDER] FPS: {fps:.1f}, Bytes/s: {sent_bytes/elapsed:.0f}, Throughput: {throughput_kbps:.1f} kbps")
            sent_frames = 0
            sent_bytes = 0
            stat_start = now

        next_frame_time = now + frame_time


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[UDP-SENDER] Shutting down...")