# Phase 3 notes

## Milestone 3.1: environment and AI worker

```mermaid
flowchart LR
  B[Browser] --> N[Nginx] --> A[FastAPI API, no PyTorch]
  A --> P[(PostgreSQL)]
  A -->|queue: celery| R[(Redis)]
  R -->|queue: celery| F[File worker: FFmpeg]
  R -->|queue: ai| W[AI worker: PyTorch, CPU or GPU]
  F --> P
  F --> V[(videos)]
  A --> V
  W -. Milestone 3.6 .-> P
  W -. Milestone 3.6 .-> V
```

- The API does not send AI tasks yet. No database change in this milestone.
- The AI worker has its own image (`Dockerfile.ai`, `requirements-ai.txt`), one process
  (`--pool=solo`) and a 2 GB memory limit (to be measured).
- `solo` does not enforce Celery time limits; real analysis tasks need their own deadline.
- `AI_DEVICE=auto` uses the GPU if a test operation succeeds, otherwise the CPU.

## Verified versions

| Check | Evidence |
|---|---|
| torch 2.15.0 wheels for Linux x86_64, Python 3.12, 3.13 and 3.14 | PyPI file list; installed on 3.14 |
| Installed build is CUDA 13.2 and includes `sm_86` (RTX 2050) | read from the installed binary |
| torchvision 0.29.2 with torch 2.15.0 | requires torch>=2.14.0; installed and NMS ran on CPU |
| Host GPU on the owner's laptop (RTX 2050, Python 3.14.4, 2048x2048 matrix multiply on `cuda:0`) | reported by the owner; not the project's `check_gpu.py` |
| CUDA 13.2 Linux driver minimum 595.71.05 (13.x family: 580) | NVIDIA release notes |

The CUDA version in `nvidia-smi` is the newest the driver supports. It is not installed
software and is not the runtime PyTorch uses; PyTorch brings its own.

## Milestone 3.1 acceptance

| Requirement | State |
|---|---|
| Separate AI worker, own image and requirements, `ai` queue | built; tested natively |
| GPU or CPU selection with fallback | CPU tested; host GPU reported by owner |
| `scripts/check_gpu.py` on the owner's GPU | **pending** |
| AI worker image builds | **pending**; the locked install step passed outside Docker on Python 3.13 |
| Container sees the GPU and `device_check` reports `cuda` | **pending** |
| Licence register | done; NVIDIA CUDA EULA awaits owner approval |

Milestone 3.2 starts only after the pending rows pass and the owner approves.

## Milestone 3.2: person detection

### Audit before the work (2026-12-26)

| Area | What existed |
|---|---|
| AI code | `app/ai`: device selection, self-test, Celery app, one task (`device_check`) |
| Videos | uploaded by the API to `STORAGE_DIR/videos/<uuid>.<ext>` on the `videos` volume |
| Jobs | `analysis_jobs` (pending, processing, completed, failed; `result` JSON); `job_type` is restricted by the database to `metadata` and `integrity_check` |
| AI worker | `ai` queue, solo pool; no database access, secrets or video volume |
| Dependencies | torch, torchvision, celery; no model |
| Frontend | "Analysis Studio" is a placeholder; there is no video player |

### Step 1: detector (built)

`app/ai/detect.py` samples frames with FFmpeg, runs YOLOX on the GPU or CPU and returns, per
sampled frame, a timestamp and person boxes (fractions of the frame) with confidence. A damaged
video raises an error instead of returning partial results. It counts persons per frame, not
different people: there is no tracking and no identification.

| Setting (environment or option) | Default |
|---|---|
| `AI_MODEL` / `--model` | `yolox_tiny` (416 px); `yolox_s` (640 px) is slower and more accurate |
| `AI_SAMPLE_FPS` / `--sample-fps` | 2 |
| `AI_CONFIDENCE` / `--confidence` | 0.35 |
| `AI_BATCH_SIZE` / `--batch-size` | 4, halved automatically if GPU memory runs out |
| `AI_DEVICE` / `--device` | auto |

Run on a video inside the container:

```bash
docker compose -f docker-compose.yml -f docker-compose.override.yml -f docker-compose.ai.yml -f docker-compose.ai-gpu.yml cp clip.mp4 ai-worker:/tmp/clip.mp4
docker compose -f docker-compose.yml -f docker-compose.override.yml -f docker-compose.ai.yml -f docker-compose.ai-gpu.yml exec ai-worker python -m app.ai.detect /tmp/clip.mp4
```

### Step 2: job integration (planned, needs approval for the migration)

Migration `0003`:

1. `analysis_jobs`: allow `job_type = 'person_detection'`; add `progress` (0 to 100, default 0).
2. New table `detections`: `job_id` (deleted with its job), `frame_index`, `timestamp_ms`,
   `label`, `confidence`, `x1`, `y1`, `x2`, `y2`; indexed by job and frame.

No existing row is changed. Downgrading deletes detection jobs and their results. Back up the
database before applying it. The Docker `migrate` service applies it on the next start.

The AI worker stays without database access: it mounts the videos read-only and sends progress
and result batches to the existing file worker, which writes them. New endpoints start a
detection job and read its results, with the existing permissions and visibility rules. A job
is completed only after every batch is stored.

### Step 3: Analysis Studio (planned)

Status, progress, summary and timestamps; boxes drawn over still frames extracted on request
(there is no video player, and AVI does not play in browsers).
