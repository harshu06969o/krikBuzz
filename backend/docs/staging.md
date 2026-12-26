# Staging prerequisites

No public host or publication is authorized. See [decisions](decisions.md).
The old Node deployment files are retired. For an approved isolated Compose project, provision private credentials separately, set APP_ENV=production, PUBLIC_ORIGIN to the exact HTTPS origin, SITE_ADDRESS to the approved hostname, HTTP_BIND and HTTPS_BIND to approved addresses on ports 80 and 443. Keep both data services private. Validate Compose, DNS, TLS, backups, rollback and outbound access first. Verify exact health, readiness, SPA deep links and /ws/health over WSS before any release. Keep volumes across restarts.
