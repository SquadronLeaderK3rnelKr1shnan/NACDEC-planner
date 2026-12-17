# S-ARM Mission Hub (NACDeC-X)

Organizational and coordination workspace for the 5-member S-ARM team (`Pranav`, `Ashish`, `Himaghna`, `Ravi`, `Shreeya`).

## Local Run

```bash
pip install -r requirements.txt
python app.py
```

Open `http://localhost:5000`. Redis (`REDIS_URL`) is optional; the app falls back to SQLite (`sarm.db`) if Redis is offline.

## Deploy on Render

1. Push this folder to a GitHub/GitLab repository.
2. In Render, choose **New + -> Blueprint** (uses `render.yaml`) or **Web Service** with:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app`
   - Health Check Path: `/api/health`
3. Optionally attach a Render Key Value (Redis) as `REDIS_URL` and Render PostgreSQL as `DATABASE_URL`.
