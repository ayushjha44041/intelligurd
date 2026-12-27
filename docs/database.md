# Database

PostgreSQL 16, managed by Alembic. UUID primary keys and timezone-aware timestamps.

| Revision | Adds |
|---|---|
| 0001 | roles, permissions, role_permissions, users, invitations, refresh_sessions, password_reset_tokens, audit_logs |
| 0002 | video_sources, uploaded_videos, analysis_jobs, and permissions video:upload, video:delete, analysis:view, analysis:start |

```mermaid
erDiagram
  users ||--o{ video_sources : created_by
  users ||--o{ uploaded_videos : uploaded_by
  users ||--o{ analysis_jobs : requested_by
  video_sources |o--o{ uploaded_videos : source_id
  uploaded_videos ||--o{ analysis_jobs : video_id
```

| Table | Main columns | Rules |
|---|---|---|
| video_sources | name, source_type, stream_url_encrypted, location, is_enabled, connection_status | unique name; a URL exactly when the type is rtsp |
| uploaded_videos | original_filename, stored_name, size_bytes, sha256, status, duration_seconds, fps, width, height, codec | size above zero; status pending_validation, ready or rejected |
| analysis_jobs | job_type, status, attempts, result, error_message | one pending or processing job per video and type |

Deleting a user or source sets the reference to null. Deleting a video deletes its jobs.
Video files are on disk, not in the database.

`alembic downgrade 0001` removes the Phase 2 tables **and their data**; video files stay on disk.
