# G02 — Panduan Pengujian

## Instalasi Library

```bash
py -m pip install opencv-python numpy
```

> Tidak perlu library tambahan — `socket`, `struct`, `threading`, `json`, `time` sudah built-in Python.

---

## G02a — Webcam Web App

### Struktur Jalankan

```
Terminal 1  →  g02a/server/http_server.py   (HTTP Server + Webcam)
Terminal 2  →  g02a/client/udp_receiver.py  (Penerima UDP, tampil OpenCV)
Terminal 3  →  g02a/server/udp_sender.py    (Pengirim UDP)
Browser     →  http://127.0.0.1:8000/
```

### Langkah Pengujian

**Terminal 1 — HTTP Server**
```bash
cd g02a/server
py http_server.py
```
✅ Output: `Listening on 0.0.0.0:8000` dan `Camera index: 0`

---

**Browser — Preview & Camera Control**

Buka: `http://127.0.0.1:8000/`

- Frame webcam muncul otomatis
- Dropdown **Camera 0 / Camera 1** untuk switch kamera
- Cek endpoint manual:
  - `http://127.0.0.1:8000/frame` → download JPEG langsung
  - `http://127.0.0.1:8000/stats` → JSON statistik server

---

**Terminal 2 — UDP Receiver**
```bash
cd g02a/client
py udp_receiver.py
```
✅ Output: `Listening on 0.0.0.0:5005`, window OpenCV terbuka (kosong sampai sender jalan)

---

**Terminal 3 — UDP Sender**
```bash
cd g02a/server
py udp_sender.py
```
✅ Output: `FPS: ~8.0 | Throughput: xxx kbps`

---

### Verifikasi G02a ✅

| Cek | Ekspektasi |
|-----|-----------|
| Window OpenCV | Menampilkan frame webcam realtime |
| Terminal 2 log | `Packets/s > 0`, `Frames/s ≈ 8` |
| Dropdown switch | Frame berganti source kamera |
| `/stats` endpoint | JSON dengan `frames_served`, `avg_fps`, `camera_index` |

---

## G02b — Browser Window Mirror

### Struktur Jalankan

```
Terminal 1  →  g02b/server/http_server.py   (HTTP Server, terima upload frame)
Terminal 2  →  g02b/client/udp_receiver.py  (Penerima UDP, tampil OpenCV)
Terminal 3  →  g02b/server/udp_sender.py    (Pengirim UDP)
Browser     →  http://127.0.0.1:8000/
```

### Langkah Pengujian

**Terminal 1 — HTTP Server**
```bash
cd g02b/server
py http_server.py
```
✅ Output: `Listening on http://127.0.0.1:8000`

---

**Browser — Teacher Screen Share**

Buka: `http://127.0.0.1:8000/`

1. Klik **Start Sharing Window**
2. Pilih window/tab yang ingin di-mirror (PowerPoint, tab browser, dll.)
3. Klik **Share**

✅ Kolom kiri = preview lokal | Kolom kanan = frame dari `/frame` (mirrored)

Cek stats: `http://127.0.0.1:8000/stats`
```json
{
  "frames_uploaded": ...,
  "frames_served": ...,
  "upload_fps": ...,
  "last_frame_size": ...,
  "last_upload_age_ms": ...
}
```

---

**Terminal 2 — UDP Receiver**
```bash
cd g02b/client
py udp_receiver.py
```
✅ Output: `Listening on 0.0.0.0:5005`, window OpenCV siap

---

**Terminal 3 — UDP Sender**
```bash
cd g02b/server
py udp_sender.py
```
✅ Output: FPS & throughput aktif

---

### Verifikasi G02b ✅

| Cek | Ekspektasi |
|-----|-----------|
| Window OpenCV | Mirror dari screen yang di-share |
| Stats `uploaded` | Terus naik selama sharing aktif |
| Stats `served` | Naik saat UDP sender fetch frame |
| Klik **Stop Sharing** | Upload berhenti, `age` membeku |

---

## Troubleshooting

| Gejala | Penyebab | Solusi |
|--------|----------|--------|
| `ModuleNotFoundError: cv2` | OpenCV belum install | `py -m pip install opencv-python` |
| `ModuleNotFoundError: numpy` | NumPy belum install | `py -m pip install numpy` |
| Camera tidak terbuka (G02a) | Index kamera salah / dipakai app lain | Ganti `CAMERA_INDEX = 1` di `http_server.py`, tutup Zoom/Teams |
| `/frame` → 500 error | Kamera gagal baca frame | Restart Terminal 1, cek kamera di Device Manager |
| UDP Receiver tidak tampil frame | Sender belum jalan / port terblokir | Pastikan ketiga terminal aktif, cek firewall izinkan port **5005** |
| G02b mirrored kosong | Browser belum upload frame | Klik **Start Sharing** di browser **sebelum** jalankan UDP Sender |
| FPS sangat rendah | CPU tinggi / kualitas JPEG terlalu besar | Turunkan `JPEG_QUALITY` di `http_server.py` (default: 45) |
| Port 8000 already in use | Server sebelumnya masih jalan | `taskkill /F /IM python.exe` lalu restart |
| `getDisplayMedia` tidak muncul | Browser lama / bukan localhost | Gunakan Chrome/Edge terbaru di `http://localhost:8000` |

---

## Port Reference

| Port | Komponen | Protokol |
|------|----------|----------|
| 8000 | HTTP Server | TCP |
| 5005 | UDP Stream | UDP |

---

## Packet Format (Referensi)

```
[frame_id : 4 bytes] [chunk_id : 2 bytes] [total_chunks : 2 bytes] [payload_len : 2 bytes] [payload : N bytes]
Header total : 10 bytes | Max packet : 1200 bytes | Max payload : 1190 bytes
```

- **UDP mode:** fire-and-forget (tanpa ACK/retry)
- **Max frame size:** 100,000 bytes
- **Target FPS:** 8
- **Frame timeout:** 2 detik
