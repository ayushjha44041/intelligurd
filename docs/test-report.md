# Test report, 2026-12-26

Phase 1, Phase 2 and Phase 3 Milestone 3.1. All results below come from a Linux x86_64 cloud
test machine **without a GPU**, unless marked "owner's laptop".

## Passed

| Check | How | Result |
|---|---|---|
| Backend tests, Python 3.14.6, with PyTorch | `pytest app/tests`, real PostgreSQL 16 and FFmpeg | 62 passed, 1 skipped (real GPU) |
| Backend tests, Python 3.13, without PyTorch | same | 58 passed, 1 skipped (device test module) |
| Frontend unit tests (Node 22.24) | `npm test` | 4 passed |
| Type check and production build | `npm run build` | passed; warning that the 3D chunk is over 500 kB (it is lazy-loaded) |
| npm security audit | `npm audit` | 0 known vulnerabilities |
| Migrations | upgrade, `alembic check`, downgrade, upgrade | passed; no difference from models; head 0002 |
| Browser tests | Playwright against the built frontend on Nginx, API, worker, RTSP test server | 8 of 8 passed |
| `scripts/verify.py live --no-docker` | same stack | 18 passed, 0 failed |
| AI worker | native process, only broker address in its environment | device check ran on CPU; file worker received no AI task; health-check command passed |
| `AI_DEVICE=cuda` without a GPU | direct call | fails with "PyTorch cannot see a CUDA GPU", as intended |
| Camera password in API and worker logs | text search | not found |
| Compose configuration | `docker compose config`, base, override, AI, GPU | all four valid |

The browser tests used a copy of `deploy/nginx.conf` pointing at local addresses.

Owner's laptop (reported by the owner): Ubuntu 26.04.1, Python 3.14.4, torch 2.15.0+cu132,
RTX 2050 (compute capability 8.6), a 2048x2048 matrix multiply ran on `cuda:0`.

## Not tested

- **No Docker image was built or started** (backend, AI worker, web): the test machine cannot
  download base images. Compose files were only validated.
- **Docker GPU access** and the AI worker on a GPU.
- **The project's own GPU checks** (`scripts/check_gpu.py`, the real-GPU test).
- Memory use of the full stack on an 8 GB laptop, and GPU memory with a real model (no model yet).
- Python 3.14.4 exactly (3.14.6 was used).
- SMTP delivery, HTTPS, a physical IP camera, Windows-native (non-WSL) setup.
- `pip-audit` or any other Python vulnerability scan.

## AI worker image (second round, 2026-12-26)

| Check | Result |
|---|---|
| `pip install --require-hashes -r requirements-ai.lock`, empty Python 3.13 environment | passed; torch 2.15.0+cu132, torchvision 0.29.2+cu132, CUDA 13.2; `pip check` clean |
| Worker started from only the files the image copies | task registered, health-check command passed, device check ran on CPU |
| `app.ai.selftest` | passes on CPU; `--require-cuda` fails without a GPU |
| Backend tests, Python 3.13 with PyTorch | 63 passed, 1 skipped |
| Compose configuration, CPU and GPU | valid |

Owner's laptop (reported): Docker GPU test with `nvidia/cuda:12.4.1-base-ubuntu22.04` shows the
RTX 2050; `api`, `db`, `redis`, `worker` healthy and `web` running. `ai-worker` not yet built.

## Milestone 3.2 step 1: detector (2026-12-26)

Development machine: 2 CPU cores (Xeon 2.3 GHz), no GPU, Python 3.13, torch 2.15.0.

Backend tests: 68 passed, 2 skipped (GPU tests).

| Video (10 s at 2 samples/s unless noted) | Model | Persons per frame | Frames/s, whole run | Inference ms/frame |
|---|---|---|---|---|
| one person | tiny | 1 in 20 of 20 | 29.4 | 28.9 |
| two persons | tiny | 2 in 20 of 20 | 27.9 | 30.3 |
| no person, 60 s 1280x720 | tiny | 0 in 120 | 31.2 | 30.9 |
| one person | s | 1 in 20 of 20 | 9.6 | 98.3 |
| two persons | s | 2 in 20 of 20 | 9.8 | 95.6 |
| no person, 60 s 1280x720 | s | 0 in 120 | 10.0 | 98.2 |

Frames/s includes video decoding, not model loading. Largest process memory: 1124 MB.

The person videos repeat one still photograph (NASA astronaut portrait from scikit-image,
public domain), side by side for two persons. They show that the pipeline works; they say
**nothing about accuracy on CCTV footage**. Not measured: GPU speed or memory, real CCTV,
the AI image build.

## Fixed in this round

| Problem | Fix |
|---|---|
| Disabling a camera while a connection check was queued left it "checking" with the button disabled for good | worker resets the status; button allows "Check again" (also covers a worker that was down) |
| Cancelling an upload during session renewal still uploaded the file | checked before sending |
| Deleting a camera source during an upload gave a server error | clear 409 message, file removed |
| A malformed host name could crash a connection check | reported as unreachable |
| Docker build contexts could include a local virtual environment and stored videos | `.dockerignore` files |
| Python dependencies were unpinned | pinned to the tested versions |
| AI worker had no health check | added |

## Not built (later phases, not defects)

AI detection, tracking, zones and scene profiles (Phase 3, later milestones); alerts, evidence
and notifications (Phase 4); analytics and charts (Phase 5); retention, face blurring and
access logs for evidence (Phase 6). Dashboard panels and menu entries for these say so.
Also from the original brief and not built: video playback, WebSocket updates (the screens
poll), and dashboard panels for source health and recent activity.
