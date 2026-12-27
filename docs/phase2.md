# Phase 2 implementation notes

## How an upload is processed

1. The API checks the login and permission before reading the body.
2. The raw body is streamed to a temporary file, counting bytes and hashing as it arrives.
3. Extension and file signature must agree. The file gets a random name.
4. A `metadata` job runs FFprobe and decodes the first frame. The video becomes `ready`,
   or `rejected` and its file is removed.
5. An `integrity_check` job, started by a user, decodes every frame. No AI is involved.

FFmpeg is given a forced demuxer and only the `file` protocol for uploads, so a crafted file
cannot make it open other files or network addresses.

## Jobs

PostgreSQL holds job state; Redis only carries messages. A job is claimed with a single
conditional update, so duplicate delivery does nothing. Temporary errors are tried three
times; a bad file fails at once. A job stuck for 40 minutes can be started again.

## Camera URLs

Encrypted with Fernet. Responses show only scheme, host and port, and only to administrators.
Loopback, link-local and multicast targets are refused. Private LAN addresses are allowed
because cameras use them.

## Known limitations

- Connection status is from the last manual check; nothing monitors streams continuously.
- Live streams are registered and checked, not recorded or processed.
- No video playback or download yet.
- "Authorized sources" for operators means all enabled sources; there is no per-user assignment.
- While a check runs, the stream URL is visible in the worker's process list.
- An RTSP server's redirects are followed by FFmpeg and are not re-checked.
- Uploads cannot be resumed, and there is no total storage quota or retention policy.
- A large upload without a valid login is refused with 502 from Nginx instead of 401.
- If Redis is down, rate-limited actions (sign-in, upload, start job) return 503.
- A check queued while the worker is down stays "checking" until you press **Check again**.
- A crashed worker's job is redelivered only after about an hour.
- On Windows, the `solo` worker pool does not enforce Celery task time limits; FFmpeg
  calls still have their own timeouts.
- Docker images have not been built or started yet (see [test-report.md](test-report.md)).
