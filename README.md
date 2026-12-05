# TI Downloader — MVP

A starter video downloader with a static frontend and a FastAPI backend.

## Stack
- Frontend: HTML, CSS, vanilla JavaScript
- Backend: Python + FastAPI
- Media extraction: yt-dlp
- Audio extraction / media merging: FFmpeg

## Supported sources and permitted use
The backend has an explicit host allowlist for YouTube, Vimeo, Dailymotion, and Archive.org. It is intended only for public content that you own or are authorized to download. It does not bypass DRM, login walls, paywalls, or access controls. Adult-content domains are not supported.

## Run locally
1. Install Python 3.11+ and FFmpeg, and ensure `ffmpeg` is available on PATH.
2. Open a terminal in `backend/`:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app:app --host 0.0.0.0 --port 8000
   ```
3. In another terminal, serve the frontend:
   ```bash
   python -m http.server 5500 --directory frontend
   ```
4. Open http://localhost:5500.

The frontend API URL is set in `frontend/config.js`.

## Deploy
Netlify can host the static frontend. The FastAPI + yt-dlp + FFmpeg backend must run separately on a host that supports a persistent Python process and FFmpeg. Set `API_BASE` in `frontend/config.js` to the backend's HTTPS URL and set the backend environment variable `CORS_ORIGINS` to the exact frontend origin.

Free backend tiers may sleep or limit CPU, runtime, and bandwidth; free hosting is suitable for testing but is not guaranteed to be fast or always available.

## Before public launch
Add authentication or stronger abuse controls, a durable job queue, per-user quotas, monitoring, and a clear privacy/retention policy. Do not expose an unrestricted public download proxy.
