# Deployment notes (Phase 8)

This app is designed as a **personal** app: one user, no login. Read the
security section before exposing it to the internet.

## Option A: Run on your own PC / home server (recommended)

Backend (production mode, no `--reload`):
```bash
cd backend && source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```
Use **1 worker**: background ingestion, the Chroma client and the Whisper
model live in one process. More workers = several copies of the models in RAM.

Frontend:
```bash
cd frontend
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run build   # the URL is baked in at build time
npm start                                                 # http://localhost:3000
```

Keep them running with systemd (example `~/.config/systemd/user/losrag-api.service`):
```ini
[Unit]
Description=LosRAG API
After=network.target

[Service]
WorkingDirectory=%h/Downloads/LosRAG/backend
ExecStart=%h/Downloads/LosRAG/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=on-failure

[Install]
WantedBy=default.target
```
```bash
systemctl --user daemon-reload && systemctl --user enable --now losrag-api
```

## Option B: Access from your phone / other devices
- Same Wi-Fi: run uvicorn with `--host 0.0.0.0`, build the frontend with
  `NEXT_PUBLIC_API_URL=http://<pc-ip>:8000`, add `http://<pc-ip>:3000` to `CORS_ORIGINS`.
- Outside home: use **Tailscale** (private VPN) instead of opening ports.

## Option C: Cloud VPS
- A 4B model needs ~4–6 GB RAM (CPU works, but is slow); a GPU VPS is much faster.
  Or set `LLM_PROVIDER=claude` so the VPS only runs `bge-m3` (~1.2 GB).
- Put **Caddy** or **Nginx** in front for HTTPS. For `/ask/stream`, disable
  response buffering (Nginx: `proxy_buffering off;`) or tokens arrive all at once.
- Raise the proxy's upload limit (Nginx: `client_max_body_size 500M;`).

## Security checklist (before exposing it publicly)
- [ ] **Add authentication.** There is none: anyone who can reach the API can read and delete your documents.
      Simplest: put the app behind Tailscale, or behind Caddy `basic_auth`.
- [ ] Never commit `backend/.env` (contains `ANTHROPIC_API_KEY`). It is in `.gitignore`.
- [ ] Set `CORS_ORIGINS` to your real frontend URL only.
- [ ] Keep `MAX_UPLOAD_MB` reasonable.

## Backups
Everything is in `backend/data/`:
- `uploads/`: original files
- `chroma/`: vectors (can be rebuilt by re-uploading)
- `app.db`: document list + chat history

Stop the API, then copy the folder: `tar czf losrag-backup.tar.gz backend/data`.

## Upgrading models
If you change `EMBED_MODEL`, old vectors don't match new ones: stop the API,
delete `backend/data/chroma` and `backend/data/app.db`, start it again, and
re-upload your files. Changing the **LLM** needs nothing special.
