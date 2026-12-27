# API (v1)

All paths start with `/api/v1`. Send `Authorization: Bearer <access token>`.
With `ENVIRONMENT=development`, interactive docs are at `http://localhost:8000/api/docs`.

| Method and path | Permission | Notes |
|---|---|---|
| POST /auth/login, /auth/refresh, /auth/logout | public / refresh cookie | |
| POST /auth/register | invitation token | |
| POST /auth/forgot-password, /auth/reset-password | public / reset token | |
| GET /users/me | signed in | |
| GET /users | users:view | returns a list |
| PATCH /users/{id} | users:manage | `is_active`, `role`; not your own account |
| POST /invitations | users:manage | |
| GET /sources | sources:view | `search`, `source_type`, `enabled` |
| POST /sources | sources:manage | |
| GET /sources/{id} | sources:view | |
| PATCH /sources/{id} | sources:manage | enable or disable with `is_enabled` |
| DELETE /sources/{id} | sources:manage | videos are kept |
| POST /sources/{id}/check | sources:manage | queues a connection check |
| POST /videos/upload?filename=&source_id= | video:upload | raw file as the body |
| GET /videos | video:view | `search`, `status`, `source_id` |
| GET /videos/{id} | video:view | |
| DELETE /videos/{id} | video:delete | 409 while being processed |
| POST /analysis/start | analysis:start | `{"video_id": "..."}` |
| GET /analysis | analysis:view | `status`, `video_id` |
| GET /analysis/{id} | analysis:view | |
| GET /audit-logs | audit:view | `action` prefix |

`GET /api/health` is public and unversioned.

Lists for sources, videos, jobs and audit logs take `limit` (1 to 100) and `offset`, and
return `{items, total, limit, offset}`.

## Upload example

```bash
curl -X POST "http://localhost:8000/api/v1/videos/upload?filename=clip.mp4" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/octet-stream" \
  --data-binary @clip.mp4
```

`201` means the file was received, not that it is valid. Poll the returned job: the video
becomes `ready` or `rejected`.

## Errors

`401` not signed in, `403` not permitted, `404` missing or not visible to you, `409` conflict,
`413` too large, `415` unsupported or mismatched file, `422` invalid input, `429` rate limited,
`503` queue or rate limiter unavailable, `507` storage full.

## Roles

| | Administrator | Operator | Supervisor | Auditor |
|---|---|---|---|---|
| View sources, videos, jobs | all | enabled sources only | all | all |
| Manage sources | yes | | | |
| Upload, start jobs | yes | yes | | |
| Delete videos | yes | | | |
| Audit log | yes | | yes | yes |
| View users | yes | | | yes |
| Manage users | yes | | | |
