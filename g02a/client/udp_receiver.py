import socket
import struct
import time
import cv2
import numpy as np

UDP_IP = "0.0.0.0"
UDP_PORT = 5005

HEADER_FORMAT = "!IHHH"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
FRAME_TIMEOUT = 2.0
MAX_ACTIVE_FRAMES = 20


def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((UDP_IP, UDP_PORT))
    sock.settimeout(FRAME_TIMEOUT)

    frames = {}  # frame_id -> {"chunks": {}, "total": N, "ts": time}
    display_window = "UDP Frame Receiver"
    cv2.namedWindow(display_window, cv2.WINDOW_AUTOSIZE)

    received_packets = 0
    received_frames = 0
    stat_start = time.time()

    print(f"[UDP-RECEIVER] Listening on {UDP_IP}:{UDP_PORT}")

    try:
        while True:
            try:
                packet, addr = sock.recvfrom(1200)
                received_packets += 1

                # A19: Validate header size and unpack
                if len(packet) < HEADER_SIZE:
                    continue
                frame_id, chunk_id, total_chunks, payload_len = struct.unpack(
                    HEADER_FORMAT, packet[:HEADER_SIZE]
                )
                payload = packet[HEADER_SIZE:HEADER_SIZE + payload_len]

                # A20: Buffer chunks, evict old frames
                now = time.time()
                if frame_id not in frames:
                    # Evict if too many active frames
                    if len(frames) >= MAX_ACTIVE_FRAMES:
                        oldest = min(frames, key=lambda k: frames[k]["ts"])
                        del frames[oldest]
                    frames[frame_id] = {"chunks": {}, "total": total_chunks, "ts": now}

                frames[frame_id]["chunks"][chunk_id] = payload
                frames[frame_id]["ts"] = now

                # Evict timed-out frames
                expired = [fid for fid, f in frames.items()
                           if now - f["ts"] > FRAME_TIMEOUT]
                for fid in expired:
                    del frames[fid]

                # A21: Reassemble if complete
                fd = frames[frame_id]
                if len(fd["chunks"]) == fd["total"]:
                    ordered = b"".join(fd["chunks"][i] for i in range(fd["total"]))
                    del frames[frame_id]

                    arr = np.frombuffer(ordered, dtype=np.uint8)
                    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                    if img is not None:
                        cv2.imshow(display_window, img)
                        received_frames += 1

                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

            except socket.timeout:
                pass

            now = time.time()
            if now - stat_start >= 1.0:
                elapsed = now - stat_start
                pps = received_packets / elapsed
                fps = received_frames / elapsed
                print(f"[UDP-RECEIVER] Packets/s: {pps:.0f}, Frames/s: {fps:.1f}, Active: {len(frames)}")
                received_packets = 0
                received_frames = 0
                stat_start = now

    except KeyboardInterrupt:
        print("\n[UDP-RECEIVER] Shutting down...")
    finally:
        sock.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()