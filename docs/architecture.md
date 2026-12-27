# Architecture

```mermaid
flowchart LR
  B[Browser: React SPA] --> N[Nginx]
  N -->|/api| A[FastAPI]
  A --> P[(PostgreSQL)]
  A -->|jobs, rate limits| R[(Redis)]
  R --> W[Celery worker: FFmpeg]
  W --> P
  A --> S[(Video files)]
  W --> S
  W -->|connection check| C[RTSP camera]
  R -->|queue: ai| AI[AI worker: PyTorch, device check only]
  AI -. later Phase 3 .-> P
```

Solid lines exist today. See [api.md](api.md) and [database.md](database.md).

## Security decisions

- Argon2 password hashes.
- 15-minute access token held in memory. 7-day rotating refresh token in an HttpOnly,
  SameSite=Strict cookie. Reusing a rotated token ends that login.
- Only hashes of refresh, invitation and reset tokens are stored.
- Invitation and reset tokens travel in the URL fragment, keeping them out of server logs.
- Permissions are checked in the API. Frontend route guards are for usability only.
- Sign-ins, failures, invitations and password resets are written to `audit_logs`.

## Known gaps

See [phase2.md](phase2.md). Also: no per-account login lockout, and expired sessions and
tokens are not yet purged.

## Contracts for Phase 3

Each AI stage is a replaceable module with a typed input and output:
`Detector(frame) -> detections`, `Tracker(detections) -> tracks`,
`ZoneRule(tracks, polygons) -> candidates`, `TemporalModel(clip) -> score`,
`Verifier(candidate, scene) -> alert or reject`.
The baseline is the detector plus zone rule without verification.

## Roadmap

| Phase | Scope |
|---|---|
| 2 | Done: sources, upload and validation, job queue, user administration, audit viewer |
| 3 | Milestone 3.1 (AI worker and device selection) built. Next: detection, tracking, zones, fall-like motion, scene and temporal verification |
| 4 | Alerts, evidence, review, notifications |
| 5 | Evaluation, baseline comparison, analytics charts |
| 6 | Retention, access logs, face blurring, security testing |
| 7 | Integration, optimisation, deployment and demonstration |
