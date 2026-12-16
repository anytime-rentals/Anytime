# INFRASTRUCTURE COST ESTIMATE — ANYTIME

**Target Region:** India (`BLR1` Bengaluru on DigitalOcean; compared against `ap-south-1` Mumbai on AWS)  
**Currency & Taxes:** Base cloud unit prices are shown in **USD** (INR conversion shown for planning at **1 USD ≈ ₹85**; Indian entities must budget **+18% GST** on cloud invoices unless offset via ITC).

> **Pricing Transparency Rule:** Provider rates cited under *Unit Basis* reflect verified public list pricing gathered during M6 research. **Monthly Tier Totals are estimates** assuming normal utilization within stated traffic/storage bands and exclude payment gateway fees or paid SMS/KYC vendor contracts unless noted.

---

## 1. Verified Provider Baseline Unit Prices (USD)

### Primary Stack: DigitalOcean (`BLR1` Bengaluru, India)

| Resource | Verified Published Price | Key Inclusions / Notes |
| --- | --- | --- |
| **App Platform Container (Shared CPU)** | **$5/mo** (512 MiB, 50 GiB xfer), **$12/mo** (1 vCPU/1 GiB, 150 GiB xfer, scalable), **$25/mo** (1 vCPU/2 GiB, 200 GiB xfer) | Automatic container deploy + TLS; **$0.01/GiB** transfer overage |
| **Droplets (Regular SSD)** | **$12/mo** (1 vCPU/2 GiB, 2 TiB xfer), **$24/mo** (2 vCPU/4 GiB, 4 TiB xfer), **$48/mo** (4 vCPU/8 GiB, 5 TiB xfer) | Predictable generous egress bundle inside `BLR1` |
| **Regional HTTP Load Balancer** | **$12.00/mo** per node | Automated Let's Encrypt TLS, WebSocket upgrades, up to 10k RPS / 10k concurrent WS |
| **Managed PostgreSQL 16** | **$15.00/mo** single-node (1 vCPU/1 GiB) · **$30.00/mo** HA starter (primary + standby) | Intra-VPC DB traffic **free**; extra storage ~$0.215/GiB-mo |
| **Managed Valkey (Redis-compatible)** | **$15.00/mo** single-node (1 GiB) · **$30.00/mo** HA (2 GiB primary + standby) | Drop-in replacement for Redis 7 Pub/Sub + TTL cache + rate limits |
| **Spaces Object Storage (`BLR1`)** | **$5.00/mo** base | Includes **250 GiB** storage + **1 TiB** outbound transfer (**$0.02/GiB** extra storage, **$0.01/GiB** extra egress; internal `BLR1` transfer free) |
| **Map Tiles (Commercial OSM)** | **MapTiler Flex: $30/mo** (25k sessions) · **Stadia Maps: ~$20/mo+** entry paid tier · **Self-hosted PMTiles on R2/Spaces: ~$0–5/mo** | Required to replace volunteer `tile.openstreetmap.org` servers in Pilot/Production |

### Comparison Reference: AWS (`ap-south-1` Mumbai, 730 hrs/mo On-Demand)

| Resource | Verified Published Price | Key Notes |
| --- | --- | --- |
| **RDS PostgreSQL (Graviton2)** | `db.t4g.micro`: **~$11.68/mo** single / **~$23.36/mo** Multi-AZ · `db.t4g.small` (2 GiB): **~$23.36/mo** single / **~$46.72/mo** Multi-AZ | Compute only; add EBS `gp3` (~₹12–15/GB-mo) + backup storage |
| **ElastiCache Valkey** | `cache.t4g.micro` (0.5 GiB): **~$9.34/mo** single / **~$18.68/mo** Multi-AZ | ~20% cheaper than Redis OSS engine on ElastiCache |
| **ECS Fargate (ARM64 Graviton)** | `0.5 vCPU / 1 GB`: **~$9–10/mo** · `1 vCPU / 2 GB`: **~$18–20/mo** | Compute only (per-second billing) |
| **Application Load Balancer (ALB)** | **$16.43/mo** base + **$0.008/LCU-hr** (**~$22–$45/mo** typical) | Higher fixed floor than DigitalOcean ($12/mo); add NAT Gateway if using private subnets without VPC endpoints |
| **Amazon S3 (`ap-south-1`)** | **~₹2.00–2.40/GB-mo** (~$0.023–$0.028/GB) | Plus internet egress & GET/PUT requests |

---

## 2. Three-Tier Monthly Cost Estimates (DigitalOcean `BLR1`)

### Tier 1: Development & Staging

*Goal: Internal team QA, CI/CD staging deployments, Alembic dry-runs, and Playwright/load verification prior to production promotion. Note local developer machines run `docker-compose.yml` at **$0/mo**.*

| Component | Sizing | Verified Rate / Estimate | Monthly USD |
| --- | --- | --- | --- |
| Staging App Host (Next.js 3 apps + FastAPI `uvicorn --workers 2` via Docker + Caddy) | 1 × 4 GiB / 2 vCPU Droplet (`BLR1`, 4 TiB xfer) | Published Droplet price | **$24.00** |
| Managed PostgreSQL (Staging) | 1 × Single-Node (1 vCPU / 1 GiB RAM) | Published entry plan | **$15.00** |
| Redis / Valkey (Staging) | Co-located Redis container on Droplet *(or +$15 Managed Valkey single)* | Optional managed upgrade | **$0.00** *(+$15)* |
| Private Object Storage (`BLR1` Spaces) | Shared staging bucket (`< 250 GiB`, `< 1 TiB` transfer) | Published base bundle | **$5.00** |
| Cloudflare DNS + Edge TLS | Free plan | Published free tier | **$0.00** |
| Maps & Nominatim | Community OSM dev usage (`<= 1 req/s`, non-commercial staging) | Dev allowance (rate-limited) | **$0.00** |
| **Total (Dev/Staging)** | | | **$44.00/mo** *(~₹3,740/mo + GST)* |

- **Bandwidth & Capacity Limits:** 4 TiB Droplet transfer + 1 TiB Spaces transfer; suitable for internal testing & staging QA only (**no DB HA / SLA**; single-node compute).

---

### Tier 2: Small Controlled Pilot (Single City Launch, e.g. Bengaluru)

*Goal: Real public users (500–2,500 MAU, ~50–150 concurrent active users, up to 500 concurrent WebSockets tested), full HA stateful tier, zero-downtime rolling deploys, encrypted off-site backups, and commercial map tiles.*

| Component | Sizing | Basis | Monthly USD |
| --- | --- | --- | --- |
| **DigitalOcean HTTP Load Balancer (`BLR1`)** | 1 × Managed LB (TLS + sticky/WS termination) | Verified price | **$12.00** |
| **Backend API + WS Cluster (2 Workers)** | 2 × App Containers / Droplets (`1 vCPU / 2 GiB` each or `2 × $12` Droplets = `4 GiB` total) | Verified App Platform `$25×2` or Droplet `$12×2` | **$24.00–$50.00** |
| **Frontend Apps (`web`, `delivery`, `admin`)** | 1 × `2 GiB / 1 vCPU` Droplet or App Platform tier (all 3 Next.js processes behind LB) | Verified compute tier *(or Vercel Pro `$20/seat`)* | **$12.00–$25.00** |
| **Managed PostgreSQL 16 (HA)** | 1 Primary + 1 Standby (`1–2 GiB` starter HA) | Verified HA entry (`$30` starter, `$60` w/ 2 GiB) | **$30.00–$60.00** |
| **Managed Valkey (HA)** | 2 GiB Primary + Standby (Pub/Sub + cache + rate limits) | Verified HA price | **$30.00** |
| **Spaces Object Storage (`BLR1`)** | `<= 250 GiB` media/KYC + `1 TiB` CDN/egress | Verified base bundle | **$5.00** |
| **Off-Site Encrypted Backup Storage** | Secondary bucket/storage (~50–100 GiB GPG-encrypted archives) | Estimate | **$2.00–$5.00** |
| **Commercial Map Tiles** | Stadia Maps Starter / MapTiler Flex *(or self-hosted India PMTiles)* | Verified `$20–$30` *(or ~$5 R2)* | **$20.00–$30.00** |
| **Log Management & Alerts** | Grafana Cloud Free / Better Stack Free starter + Email/Slack alerts | Estimate | **$0.00–$10.00** |
| **SMS / Auth Email Provider** | Transactional email (SES/Resend free/low tier) + India DLT SMS OTPs | Estimate (volume-dependent) | **$5.00–$15.00** |
| **Estimated Total (Controlled Pilot)** | | | **~$140 – $242 / mo** *(~₹11,900 – ₹20,570/mo + GST)* |

- **Bandwidth & Capacity Assumptions:** ~200–500 GB/mo outbound HTTP/media traffic (comfortably inside Spaces 1 TiB + Droplet/LB allowances); 500+ concurrent WebSockets verified (`500/500 OK` on 2 workers in load test).
- **Scaling Ceiling:** Up to ~2,500–5,000 MAU or until sustained DB write CPU or Nominatim `1 req/s` geocoding cap requires upgrading PostgreSQL RAM (`2 -> 4 GiB`) and switching to commercial geocoding.

---

### Tier 3: Growing Marketplace (Multi-City India)

*Goal: 15,000–50,000+ MAU, multi-city concurrent rentals, heavy condition evidence photo/video uploads, dedicated log/metrics aggregation, and commercial map/geocoding + KYC integrations.*

| Component | Sizing | Basis | Monthly USD |
| --- | --- | --- | --- |
| **Load Balancing & Edge WAF** | Managed HA LB (`$24`, 2 nodes) + Cloudflare Pro (`$20`) | Verified + published Cloudflare Pro | **$44.00** |
| **Backend API + WS Cluster** | 3–4 × `4 GiB / 2 vCPU` nodes (`$24–$50` each) — ~8–12 Uvicorn workers total | Verified tier | **$96.00–$150.00** |
| **Frontend Hosting (`web`, `delivery`, `admin`)** | 2 × `2 GiB / 2 vCPU` SSR nodes (`$18×2`) or Vercel Pro (2–3 seats + overage) | Verified Droplet/Vercel rates | **$36.00–$80.00** |
| **Managed PostgreSQL 16 (HA + Read Capacity)** | 4–8 GiB RAM HA cluster + 100 GiB NVMe storage (`$120–$240` band) | Estimate scaled from DO HA tiers | **$140.00–$240.00** |
| **Managed Valkey (HA)** | 4 GiB RAM HA cluster | Estimate scaled from DO HA tiers | **$60.00** |
| **Object Storage + Evidence Media Growth** | ~1 TB storage (`250 GB base + 750 GB * $0.02 = $20`) + `2–3 TB` egress (`$5 + $20`) | Verified overage math *(or Cloudflare R2 `$18.50` / 1 TB w/ $0 egress)* | **$30.00–$45.00** |
| **Maps & Geocoding** | MapTiler/Stadia commercial overage + commercial geocoding quota | Estimate | **$80.00–$180.00** |
| **Observability (Metrics/Logs/Error Tracking)** | Managed logs + Prometheus/Grafana + Sentry | Estimate | **$35.00–$80.00** |
| **SMS OTP / Push / Email / KYC Vendor** | High-volume India DLT SMS + transactional email + optional KYC API checks | Estimate (pay-per-check KYC) | **$40.00–$150.00+** |
| **Estimated Total (Growing Marketplace)** | | | **~$561 – $1,029 / mo** *(~₹47,700 – ₹87,500/mo + GST)* |

- **AWS `ap-south-1` Equivalent Comparison:** Running a comparable HA stack on **AWS Mumbai** (`2 × ECS Fargate` or `t4g` + Multi-AZ `db.t4g.small`/`medium` RDS + Multi-AZ ElastiCache + ALB + NAT Gateway + S3 + KMS + CloudWatch) typically runs **~25–45% higher** at Pilot scale (~$200–$350/mo) due to ALB hourly/LCU fees, Multi-AZ NAT Gateway charges (`~$32–65/mo`), and cross-AZ data transfer, but becomes cost-competitive once Savings Plans (20–40% off) and enterprise IAM/KMS compliance justify the shift.
