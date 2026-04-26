const startButton = document.getElementById("start-share");
const stopButton = document.getElementById("stop-share");
const localPreview = document.getElementById("local-preview");
const mirroredFrame = document.getElementById("mirrored-frame");
const statusText = document.getElementById("status");
const statsText = document.getElementById("stats");

const CAPTURE_FPS = 8;
const JPEG_QUALITY = 0.6;
const MAX_DIMENSION = 1280;
const FRAME_REFRESH_MS = 150;
const STATS_REFRESH_MS = 1000;

let displayStream = null;
let uploadTimer = null;
let mirrorTimer = null;
let isUploading = false;
let localUploadedFrames = 0;
let localStartTimeMs = Date.now();

const uploadCanvas = document.createElement("canvas");
const uploadCtx = uploadCanvas.getContext("2d", { alpha: false });

function setStatus(text) { statusText.textContent = text; }

function refreshMirroredFrame() {
    mirroredFrame.src = `/frame?t=${Date.now()}`;
}

function scaleToMax(width, height, maxDimension) {
    const maxSide = Math.max(width, height);
    if (maxSide <= maxDimension) return [width, height];
    const ratio = maxDimension / maxSide;
    return [Math.round(width * ratio), Math.round(height * ratio)];
}

async function refreshStats() {
    try {
        const response = await fetch("/stats", { cache: "no-store" });
        if (!response.ok) { setStatus("HTTP server active, stats unavailable"); return; }
        const data = await response.json();
        const age = data.last_upload_age_ms == null ? "-" : `${data.last_upload_age_ms}ms`;
        statsText.textContent =
            `uploaded=${data.frames_uploaded} | served=${data.frames_served} | ` +
            `upload_fps=${data.upload_fps} | last_size=${data.last_frame_size}B | age=${age}`;
    } catch {
        setStatus("Cannot reach HTTP server");
    }
}

function stopSharing() {
    if (uploadTimer) { clearInterval(uploadTimer); uploadTimer = null; }
    if (mirrorTimer) { clearInterval(mirrorTimer); mirrorTimer = null; }
    if (displayStream) {
        for (const track of displayStream.getTracks()) track.stop();
        displayStream = null;
    }
    localPreview.srcObject = null;
    startButton.disabled = false;
    stopButton.disabled = true;
    setStatus("Sharing stopped.");
}

function uploadCurrentFrame() {
    if (!displayStream || isUploading) return;
    if (!localPreview.videoWidth || !localPreview.videoHeight) return;

    // B18: Scale and draw to canvas
    const [w, h] = scaleToMax(localPreview.videoWidth, localPreview.videoHeight, MAX_DIMENSION);
    uploadCanvas.width = w;
    uploadCanvas.height = h;
    uploadCtx.drawImage(localPreview, 0, 0, w, h);

    // B19: Encode to JPEG blob
    isUploading = true;
    uploadCanvas.toBlob(async (blob) => {
        if (!blob) { isUploading = false; return; }
        try {
            // B20: POST to /upload-frame
            const resp = await fetch("/upload-frame", {
                method: "POST",
                headers: { "Content-Type": "image/jpeg", "Content-Length": blob.size },
                body: blob,
            });
            if (resp.ok) {
                // B21: Update local FPS indicator
                localUploadedFrames++;
                const elapsed = (Date.now() - localStartTimeMs) / 1000;
                const fps = (localUploadedFrames / elapsed).toFixed(1);
                setStatus(`Sharing... local upload FPS: ${fps}`);
            } else {
                setStatus("Upload failed: " + resp.status);
            }
        } catch (e) {
            setStatus("Upload error: " + e.message);
        } finally {
            isUploading = false;
        }
    }, "image/jpeg", JPEG_QUALITY);
}

async function startSharing() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
        setStatus("Your browser does not support getDisplayMedia");
        return;
    }
    try {
        // B22: Request display stream
        displayStream = await navigator.mediaDevices.getDisplayMedia({
            video: { frameRate: CAPTURE_FPS },
            audio: false,
        });

        // B23: Attach to preview video
        localPreview.srcObject = displayStream;
        await localPreview.play();

        // B24: Update buttons and reset counters
        startButton.disabled = true;
        stopButton.disabled = false;
        localUploadedFrames = 0;
        localStartTimeMs = Date.now();
        setStatus("Sharing started...");

        // B25: Start upload and mirror timers
        uploadTimer = setInterval(uploadCurrentFrame, 1000 / CAPTURE_FPS);
        mirrorTimer = setInterval(refreshMirroredFrame, FRAME_REFRESH_MS);

        // B26: Auto-stop when track ends
        displayStream.getVideoTracks()[0].addEventListener("ended", stopSharing);

    } catch {
        setStatus("Screen share canceled or permission denied");
    }
}

startButton.addEventListener("click", startSharing);
stopButton.addEventListener("click", stopSharing);

mirroredFrame.addEventListener("error", () => {
    if (!displayStream) setStatus("Waiting for first uploaded frame...");
});

refreshStats();
setInterval(refreshStats, STATS_REFRESH_MS);