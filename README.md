# IntelliGuard AI

Context-aware, explainable and privacy-preserving video surveillance research platform.

**Status: Phase 2 complete; Phase 3, Milestone 3.1 (AI worker) built.** Camera sources, video
upload and background file checks work. **The web app has no AI detection yet**; the detector runs from the command line. What has and has not
been tested is in [docs/test-report.md](docs/test-report.md).

The commands below are for Ubuntu (including WSL 2). Run them from the project folder unless a
step says otherwise.

## Upgrading an existing folder

Docker names its data volumes after the folder, so keep the folder name `intelliguard-ai`.
Do not unzip over your old copy. Keep it as a backup and copy your `.env` across:

```bash
cd ~                       # or wherever your old folder is
mv intelliguard-ai intelliguard-ai-old
unzip /path/to/intelliguard-ai-complete.zip
cp intelliguard-ai-old/.env intelliguard-ai/.env
```

`.env` holds `SOURCE_ENCRYPTION_KEY`; without the same key, saved camera URLs are unreadable.
If you changed any project file yourself, or use Git in the old folder, compare before
discarding the backup.

## Configure (new installation only)

```bash
cp .env.example .env
```

Fill in `POSTGRES_PASSWORD` (letters and digits only), `SECRET_KEY` and
`SOURCE_ENCRYPTION_KEY`; the file shows how to generate them.

## Run with Docker

Needs Docker Desktop with WSL integration enabled for your Ubuntu.

```bash
docker compose up --build -d
docker compose exec api python -m app.cli create-admin you@example.com "Your Name"   # first time
python3 scripts/verify.py live
```

Open http://localhost:8080. `docker compose down` stops it and keeps your data.
(`down -v` deletes the database and videos.)

## AI worker (optional)

It can run person detection on a video file from the command line ([Phase 3 notes](docs/phase3.md));
the web app cannot start detection yet.

| Service | Job | Image | PyTorch |
|---|---|---|---|
| `api` | web API | `backend/Dockerfile` | no |
| `worker` | **file** checks with FFmpeg | `backend/Dockerfile` | no, by design |
| `ai-worker` | AI tasks (`ai` queue) | `backend/Dockerfile.ai` | yes |

`ai-worker` exists only when the AI Compose file is named, so always pass the files below.
Keep `docker-compose.override.yml` in the list: naming files with `-f` stops Docker from loading
it by itself, and you would lose the memory limits and health checks.

The image holds torch 2.15.0, torchvision 0.29.2 and CUDA 13.2 libraries on Python 3.13, pinned
in `backend/requirements-ai.lock`. Expect a download of several GB and allow about 15 GB of free
disk. Neither your Ubuntu Python nor a virtual environment affects it.

**1. Check that containers can see the GPU:**

```bash
docker run --rm --gpus=all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi
```

**2. Build (GPU and CPU use the same image):**

```bash
AI="docker compose -f docker-compose.yml -f docker-compose.override.yml -f docker-compose.ai.yml"
$AI build ai-worker
```

**3a. GPU:**

```bash
GPU="$AI -f docker-compose.ai-gpu.yml"
$GPU up -d ai-worker
$GPU exec ai-worker python -m app.ai.selftest --require-cuda    # expect: RESULT  PASS on cuda
$GPU exec ai-worker celery -A app.ai.celery_app call intelliguard.ai.device_check
$GPU logs ai-worker | grep "Device check"                       # expect: 'type': 'cuda'
```

**3b. CPU only** (also proves the fallback):

```bash
$AI up -d --force-recreate ai-worker
$AI exec ai-worker python -m app.ai.selftest                    # expect: RESULT  PASS on cpu
```

`$AI ps` should show `ai-worker` as healthy after a minute or two. `AI_DEVICE=cuda` in `.env`
makes tasks fail instead of falling back to the CPU. On an 8 GB laptop, stop it when unused:
`$AI stop ai-worker`. The `AI` and `GPU` variables last only for the current terminal.

To update pins, edit `backend/requirements-ai.txt` and run the command at the top of the lock file.

**GPU check without Docker**, in a virtual environment that has PyTorch:

```bash
source ~/intelliguard-ai-venv/bin/activate
python scripts/check_gpu.py                   # expect: RESULT  PASS on cuda
```

`pip install -r backend/requirements-ai.txt` creates such an environment from scratch. If pip
runs out of space in `/tmp`, set `TMPDIR` to a folder in your home directory first.

## Run for development

Needs Python 3.12+ (tested with 3.13 and 3.14), Node 22.22.2+ and FFmpeg. On Ubuntu 26.04:
`sudo apt install python3.14-venv ffmpeg`. Set `FRONTEND_URL=http://localhost:5173`,
`ENVIRONMENT=development`, `COOKIE_SECURE=false`, and put your database password in
`DATABASE_URL`.

**1. PostgreSQL**

```bash
docker run -d --name ig-postgres -p 127.0.0.1:5432:5432 -e POSTGRES_USER=intelliguard -e POSTGRES_DB=intelliguard -e POSTGRES_PASSWORD=YOUR_PASSWORD -v ig-pg:/var/lib/postgresql/data postgres:16-alpine
```

**2. Redis**

```bash
docker run -d --name ig-redis -p 127.0.0.1:6379:6379 redis:7-alpine
```

**3. FastAPI backend**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head
python -m app.cli create-admin you@example.com "Your Name"   # first time only
uvicorn app.main:app --reload
```

**4. Celery worker** (second terminal, same virtual environment)

```bash
cd backend
celery -A app.workers.celery_app worker --loglevel=info --concurrency=1
# Windows: add --pool=solo
```

**5. React frontend** (third terminal)

```bash
cd frontend
npm ci
npm run dev                        # http://localhost:5173
```

## Test

```bash
docker exec ig-postgres createdb -U intelliguard intelliguard_test   # wiped by the tests
cd backend
TEST_DATABASE_URL=postgresql+psycopg://intelliguard:YOUR_PASSWORD@localhost/intelliguard_test pytest app/tests
# PowerShell: $env:TEST_DATABASE_URL="postgresql+psycopg://..."; pytest app/tests

cd ../frontend
npm test
npm run build

# Browser tests: API, worker and frontend must all be running
npx playwright install chromium
E2E_EMAIL=you@example.com E2E_PASSWORD='your-password' npm run e2e
# Optional: E2E_RTSP_URL=rtsp://user:pass@host:8554/path tests the connection check
```

The browser tests create accounts and records, so use a development database only.

## Documentation

- [Architecture](docs/architecture.md)
- [API](docs/api.md)
- [Database](docs/database.md)
- [Phase 2 notes and limitations](docs/phase2.md)
- [Phase 3 notes](docs/phase3.md)
- [Test report](docs/test-report.md)
- [Licence register](docs/licenses.md) and [full inventory](docs/license-inventory.md)

## Before any real deployment

- Serve over HTTPS, with `COOKIE_SECURE=true` and `ENVIRONMENT=production`.
- Configure SMTP, or password reset cannot deliver links.
- Back up the database, the video volume and `SOURCE_ENCRYPTION_KEY`.
- Use it only with cameras and video you are authorized to process.
