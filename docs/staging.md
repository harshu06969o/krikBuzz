# Early HTTPS and WSS staging

Use only after the [hosting prerequisites](decisions.md) and deployment authorization are confirmed. Use a dedicated Linux host and a fresh Compose project. Keep Docker and database access private. Point a real DNS name to the host and confirm that any AAAA record routes correctly. Permit public TCP 80 and 443 and outbound HTTPS. [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https) manages certificates and redirects. Its [reverse proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) relays upgrades on the same origin.

1. Transfer reviewed source to the host without local environment files. Use an approved secure editor or secret manager to provision an ignored .env.stage with mode 0600. Set STAGE_DOMAIN to the hostname alone, STAGE_PG_PASSWORD and STAGE_REDIS_PASSWORD to separate random URL-safe secrets such as 32 random bytes each encoded as hex. Keep these stable across restarts. Do not print rendered configuration or share Docker inspection output.
2. In the repository root, use the explicit file list below to omit the development port mappings. Confirm only Caddy publishes ports. The web service waits on the one-shot migrator and both data services. Persist database and certificate volumes.
3. Run the external check from a different network with Node 26. Replace the example domain. Verify DNS, a trusted certificate, readiness, SPA routing, a WSS frame and normal closure. Retry after certificate issuance if needed. This only proves transport.
4. To shut down staging, run the final command on the host. Keep volumes for restart.

```sh
docker compose -p krikbuzz-stage --env-file .env.stage -f compose.yaml -f ops/stage.yaml config -q
docker compose -p krikbuzz-stage --env-file .env.stage -f compose.yaml -f ops/stage.yaml up --build -d --wait --wait-timeout 180
docker compose -p krikbuzz-stage --env-file .env.stage -f compose.yaml -f ops/stage.yaml ps -a

# External machine
node ops/smoke.ts https://stage.example.com

# Authorized host, when finished
docker compose -p krikbuzz-stage --env-file .env.stage -f compose.yaml -f ops/stage.yaml down
```

Public deployment and external TLS/WSS checks remain pending.
