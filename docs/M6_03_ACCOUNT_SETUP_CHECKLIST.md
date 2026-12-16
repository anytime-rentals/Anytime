# M6-03 ACCOUNT SETUP CHECKLIST — ANYTIME

**Designated Organization Email:** `anytimeedo@gmail.com`  
**Organization GitHub:** `https://github.com/anytime-rentals` (`Anytime.git`)  
**Scope:** Pre-provisioning checklist for external services required in M6-03 (`Staging` -> `Controlled Pilot` -> `Production`).

> **Non-Negotiable Ownership & Security Rules**
> 1. **Company Ownership Only:** Every external service, domain, billing profile, registry, API key, and admin console MUST be registered under `anytimeedo@gmail.com` (or `@<anytime-domain>` once domain email is active) — **never** Milan's personal email or personal billing/developer accounts.
> 2. **No Credentials in Git:** Never commit passwords, 2FA recovery codes, API tokens, private keys, or `.env` files into GitHub, project files, or docs. Store all credentials and backup recovery codes strictly in Anytime's password manager / secret vault with TOTP/hardware-key MFA enabled on `anytimeedo@gmail.com`.
> 3. **Approval Gate:** Do not sign up for paid tiers or enable paid billing without explicit founder approval.

---

## 1. Core Security & Credential Vault Setup (Do First)

- [ ] **Primary Account Hardening (`anytimeedo@gmail.com`):**
  - Enable Hardware Key / Authenticator App 2FA (disable SMS-only 2FA fallback).
  - Store backup recovery codes offline in Anytime's company password vault (never in repository files).
- [ ] **Company Password Manager / Secrets Vault:** Create an Anytime-owned vault (e.g. 1Password Team / Bitwarden Org) under `anytimeedo@gmail.com` for root logins, recovery codes, registrar auth codes, and break-glass API keys.
- [ ] **GitHub Organization Verification (`anytime-rentals`):**
  - Confirm `anytimeedo@gmail.com` is an **Owner** of the `anytime-rentals` GitHub organization.
  - Ensure no GitHub Actions workflows or GHCR settings depend on personal PATs.
  - Once Anytime company domain email is active, plan migration of `NOMINATIM_USER_AGENT` from `rental-platform@anytime.local` to `support@<anytime-domain>` (or `anytimeedo@gmail.com`).
  - Optional cleanup: remove legacy `intellecta` remote from developer clones when historical reference is no longer needed (`git remote remove intellecta`).

---

## 2. Domain Registrar, DNS & Edge Security

- [ ] **Domain Registrar Account (`anytimeedo@gmail.com`):**
  - Acquire/verify official Anytime domain under `anytimeedo@gmail.com` with registrar lock & WHOIS privacy enabled.
  - Store EPP/transfer auth code and recovery details in Anytime vault.
- [ ] **Cloudflare Account (`anytimeedo@gmail.com`):**
  - Onboard domain to Cloudflare DNS (`Free` tier initially; upgrade to `Pro` only when approved).
  - Configure DNS records for:
    - `@` / `www` -> Owner/Renter Web (`@anytime/web`)
    - `delivery` -> Delivery Partner App (`@anytime/delivery`)
    - `admin` -> Admin Console (`@anytime/admin`, protect additionally with Cloudflare Access / Zero Trust email allowlist)
    - `api` -> FastAPI Backend + WebSockets (`HTTPS` / `WSS`)
  - Enable `Full (Strict)` SSL/TLS mode, Always Use HTTPS, and HSTS.

---

## 3. Cloud Hosting, Container Registry & Object Storage

- [ ] **DigitalOcean Organization (`anytimeedo@gmail.com`):** *(Recommended Phase 1 India `BLR1` host; or AWS account under `anytimeedo@gmail.com` if Phase 2 selected)*
  - Register billing & GSTIN details (for India 18% GST Input Tax Credit) under Anytime's corporate entity.
  - Set monthly billing alerts (e.g., `$50`, `$150`, `$250` thresholds).
  - Provision `BLR1` (Bengaluru) VPC, Managed PostgreSQL 16 (Single-Node for Staging -> HA for Pilot), Managed Valkey/Redis, Spaces private S3 bucket (`anytime-media`), and HTTP Load Balancer.
- [ ] **Container Registry (`ghcr.io/anytime-rentals/*` or Anytime Docker Org):**
  - Primary recommended registry: **GitHub Container Registry (`ghcr.io/anytime-rentals`)** using org `GITHUB_TOKEN` (already wired in `.github/workflows/containers.yml`, zero separate Docker Hub subscription needed).
  - *If Docker Hub org is later desired:* create an Anytime Docker organization under `anytimeedo@gmail.com` (never use Milan's personal Docker Hub login in CI or servers).
  - When ready to publish Staging/Prod images from GitHub Actions, set GitHub repo variable `ANYTIME_GHCR_PUBLISH_ENABLED=true` under `anytime-rentals/Anytime` settings.

---

## 4. Transactional Messaging, Maps & Operations Integrations

- [ ] **Transactional Email (Auth OTP, Password Reset, Alerts):**
  - Register AWS SES (`ap-south-1`), Resend, or Postmark account under `anytimeedo@gmail.com`.
  - Verify domain SPF, DKIM, and DMARC DNS records; store SMTP/API key only in runtime secrets vault / GitHub Environment secrets.
- [ ] **India SMS OTP Provider (Auth OTP / Phone Verification):**
  - Register corporate DLT Entity ID & SMS gateway (MSG91 / Twilio / AWS SNS / Gupshup) under Anytime business entity & `anytimeedo@gmail.com` before launching Pilot SMS login OTPs.
- [ ] **Commercial OSM Map Tiles & Geocoding:**
  - Register **Stadia Maps** or **MapTiler** commercial plan (or provision self-hosted Protomaps PMTiles on Spaces/Cloudflare R2) under `anytimeedo@gmail.com` before public launch so `MAP_TILE_URL` & `NEXT_PUBLIC_MAP_TILE_URL` move off volunteer `tile.openstreetmap.org`.
  - Set `NOMINATIM_USER_AGENT` env var to `AnytimeMarketplace/1.0 (anytimeedo@gmail.com)` (or `support@<anytime-domain>`).
- [ ] **Monitoring, Error Tracking & Encrypted Off-Site Backups:**
  - Create Grafana Cloud / Better Stack / Sentry org under `anytimeedo@gmail.com` for centralized redacted logs, `/api/v1/health/ready` uptime probes, and error/alert routing to `anytimeedo@gmail.com`.
  - Create a separate off-site S3/R2 backup bucket under `anytimeedo@gmail.com` + generate KMS/GPG backup encryption key stored strictly in Anytime's vault (never committed to Git).
- [ ] **External KYC Provider (Optional / Deferred):**
  - Keep existing manual Admin review over private S3 KYC uploads unless founder approves a paid Indian KYC API vendor under `anytimeedo@gmail.com`.

---

## 5. GitHub Environments & Secrets Mapping (For M6-03 Execution)

Configure GitHub Environments (`staging`, `production`) inside `anytime-rentals/Anytime` under org ownership with required reviewer protection on `production`:

| Secret / Variable | Scope | Stored In Git? | Notes |
| --- | --- | --- | --- |
| `ANYTIME_GHCR_PUBLISH_ENABLED` | Repo Variable | No | Set `"true"` only when approved to publish `ghcr.io/anytime-rentals/*` |
| `JWT_SECRET_KEY` | Environment Secret | **Never** | 64-char CSPRNG per environment |
| `DATABASE_URL` | Environment Secret | **Never** | Managed PG16 `?sslmode=require` |
| `REDIS_URL` | Environment Secret | **Never** | Managed Valkey `rediss://...` |
| `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY` | Environment Secret | **Never** | Scoped to private `anytime-media` bucket |
| `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_MAP_TILE_URL` | Environment Variables | Non-secret build args | Injected cleanly per environment at image build time |
