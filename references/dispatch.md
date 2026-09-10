# Dispatch

Write a bounded ticket with absolute paths. Submit once with `herdr agent prompt`. Then wait with `herdr agent wait --status idle` (or the dialect `scan` reported).

- working: wait. Do not stack another task on the same files.
- idle or done: read the reply and the handoff file. Neither means correct.
- blocked: read the question. Answer it or ask the user.
- unknown or timeout: inspect that pane. Keep the ticket.

Do not send a blind extra Enter. Retry Enter only if visible read shows the text still sitting in the composer.

Workers get one identity handshake, then a real ticket. Consult reads the handshake before work. Failed identity is not ready.

Accept when the ticket checks pass on the current files. Otherwise send a small repair ticket after the worker settles. Log the outcome in `scaffold/comms.md`.
