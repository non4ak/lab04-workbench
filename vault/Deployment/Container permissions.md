# Container permissions
Run the final Dockerfile stage as a non-root user. Declare USER 10001 after preparing writable directories. Prefer an unprivileged port above 1024. Keep application code read-only and grant write access only to directories the service needs.
