# Production deployment (OCI + Jenkins + rootless Podman)

This is the active production path. `docker-compose.yml` stays for local runs; Jenkins
drives Podman directly via `Jenkinsfile`.

## Network

| Thing | Value |
| --- | --- |
| Podman network | `super-network` |
| Podman DNS gateway | `10.89.0.1` (rootless default; `10.89.0.1` is also reported by `podman network inspect super-network`) |
| Backend alias | `backend` (`--network-alias backend`) |
| Backend port | 8000, **not published** |
| Frontend port | 8080:80, the only published port |

`frontend/nginx.conf` resolves `backend` through `10.89.0.1`. If a host gets a different
gateway, rebuild with `--build-arg PODMAN_DNS=<gateway>` — never go back to Docker's
`127.0.0.11`, which does not exist inside a Podman network.

Check the gateway:

```sh
podman network inspect super-network --format '{{range .Subnets}}{{.Gateway}}{{end}}'
```

## Data persistence

The named volume `backend-runtime` is mounted at `/app/backend/app/runtime` and holds:

- `samajh.db` — accounts, sessions, audit trail, guide index
- `users/<user>/<guide>/` — guide JSON and MP3s

**Never run `podman volume rm backend-runtime`.** `podman rm -f` on a container is safe;
the volume is untouched. The Jenkinsfile only ever *creates* the volume if missing.

Before the first migration deploy, back it up:

```sh
podman volume export backend-runtime -o samajh-backup-$(date +%F).tar
```

Restore:

```sh
podman run --rm -v backend-runtime:/data:z -v "$PWD":/backup:ro \
  --entrypoint sh docker.io/library/python:3.12-slim \
  -c "cd /data && tar xf /backup/samajh-backup-YYYY-MM-DD.tar"
```

## Secrets

| Secret | Where |
| --- | --- |
| Docker Hub token | Jenkins credential `dockerhub-token` (string) |
| App settings (`PUBLIC_BASE_URL`, `CORS_ORIGINS`, `ADMIN_EMAILS`, `BHASHINI_*`) | Jenkins credential `samajh-env` (Secret file), passed as `--env-file` |

Nothing secret is committed. `.env`, `backend/.env` and `frontend/.env` are gitignored.

Create `samajh-env` from `.env.example`, filling in:

```ini
PUBLIC_BASE_URL=http://<oci-public-ip>:8080
CORS_ORIGINS=http://<oci-public-ip>:8080
ADMIN_EMAILS=you@hospital.org
COOKIE_SECURE=false
TRUST_FORWARDED_FOR=true
```

`COOKIE_SECURE=false` is correct for plain `http://`. If you put HTTPS in front (Caddy,
Traefik, a TLS nginx), set it to `true` at the same time as changing the URLs to `https://`,
or the browser will silently drop the session cookie.

## Tini rootless Podman caveats

1. **Port 8080 must be allowed by the host firewall** (OCI security list *and* `firewalld`
   or `iptables`). Podman rootless publishes through `pasta`/`slirp4netns`; the container is
   reachable from the host and the external IP, but not from a *different* container unless
   it is on `super-network`.
2. **`--restart unless-stopped` survives reboot only with `podman-restart.service` enabled:**

   ```sh
   systemctl --user enable --now podman-restart.service
   loginctl enable-linger <jenkins-user>
   ```

   Without linger, all containers stop when the Jenkins/build user logs out.
3. **The runtime volume already exists** from the earlier deployment. Because the backend
   image has run as `USER appuser` (uid 10001), the files inside are owned by 10001, which
   maps predictably in rootless Podman. If a container fails with `unable to open database
   file`, the volume was written by a different uid — fix ownership, do not delete it:

   ```sh
   podman unshare chown -R 10001:10001 "$(podman volume inspect backend-runtime --format '{{.Mountpoint}}')"
   ```

## Deploy

```sh
# on the Jenkins agent
git push origin master        # webhook triggers the pipeline
```

Pipeline stages: checkout -> backend tests -> build -> push -> deploy -> verify.

Deploy logs in if needed, removes only the two named containers, keeps the volume, and
waits for both HEALTHCHECKs to report `healthy`.

## Verify by hand

```sh
# 1. nginx alive
curl -fsS http://127.0.0.1:8080/healthz

# 2. proxy + backend reachable (401 is the correct answer without a session)
curl -i http://127.0.0.1:8080/api/auth/me

# 3. backend is NOT publicly reachable
curl -s -o /dev/null -w '%{http_code}\n' --max-time 3 http://127.0.0.1:8000/api/health
#    expect: 000 (refused) -- anything else means the port is published

# 4. registration works (creates the first account)
curl -i -X POST http://127.0.0.1:8080/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"full_name":"Test","email":"test@hospital.org","password":"StrongPass123","hospital_name":"Test","default_language":"hi"}'
#    expect: 200 + Set-Cookie samajh_session (HttpOnly) and samajh_csrf

# 5. health
curl -s http://127.0.0.1:8080/api/health
```

In a browser, check the full flow at `http://<oci-ip>:8080`:

1. `/register` -> account created, redirected into the workspace.
2. Refresh the page -> still signed in (cookie + `/api/auth/me`).
3. Sign out -> back to `/login`, session revoked in `sessions`.
4. Sign in again -> lands on the dashboard.
5. Open `/admin` after setting `ADMIN_EMAILS` and restarting the backend.

## Troubleshooting

| Symptom | Cause |
| --- | --- |
| `502` from nginx on `/api/...` | DNS gateway wrong or backend not on `super-network` |
| `401` on every request right after login | page and API on different origins (CORS/cookie), or `COOKIE_SECURE=true` over plain http |
| Login says "Incorrect email or password" | no such account — a fresh volume has no users, register first |
| `429 Too many attempts` | 10 per IP per 15 min; needs `TRUST_FORWARDED_FOR=true` behind nginx |
| `permission denied` on `samajh.db` | volume ownership, see the chown above |
| Containers gone after reboot | `podman-restart.service` / linger not enabled |
