#!/usr/bin/env python3
"""Repeatable concurrency, WebSocket, and throughput load test for ANYTIME.

Targets:
- >= 100 concurrent active users
- >= 500 concurrent WebSocket connections across multi-worker Redis Pub/Sub
- >= 100 read requests/sec sustained
- >= 50 chat messages/sec sustained

Run against an isolated temporary PostgreSQL database & multi-worker Uvicorn server.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import httpx
import websockets


def percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 2)
    idx = min(len(sorted_vals) - 1, max(0, int((pct / 100.0) * len(sorted_vals))))
    return round(sorted_vals[idx], 2)


@dataclass
class PhaseStats:
    latencies_ms: list[float] = field(default_factory=list)
    ok: int = 0
    errors: int = 0

    def record(self, latency_ms: float, success: bool) -> None:
        self.latencies_ms.append(latency_ms)
        if success:
            self.ok += 1
        else:
            self.errors += 1

    def summarize(self, elapsed_s: float) -> dict[str, float | int]:
        ordered = sorted(self.latencies_ms)
        total = self.ok + self.errors
        return {
            "total": total,
            "ok": self.ok,
            "errors": self.errors,
            "error_rate_pct": round((self.errors / total) * 100, 2) if total else 0.0,
            "rps": round(self.ok / elapsed_s, 2) if elapsed_s > 0 else 0.0,
            "p50_ms": percentile(ordered, 50),
            "p95_ms": percentile(ordered, 95),
            "p99_ms": percentile(ordered, 99),
        }


async def run_load_test(
    *,
    base_url: str,
    admin_email: str,
    admin_password: str,
    owners_count: int = 60,
    renters_count: int = 60,
    partners_count: int = 25,
    jobs_count: int = 250,
    ws_target: int = 500,
    read_duration_s: float = 8.0,
    chat_duration_s: float = 8.0,
) -> dict[str, object]:
    api = base_url.rstrip("/") + "/api/v1"
    ws_base = api.replace("http://", "ws://").replace("https://", "wss://")
    tag = datetime.now(UTC).strftime("%H%M%S")

    limits = httpx.Limits(max_connections=300, max_keepalive_connections=150)
    async with httpx.AsyncClient(base_url=api, timeout=20.0, limits=limits) as client:
        # 1. Authenticate admin for partner approvals & metrics snapshot
        login_res = await client.post(
            "/auth/login",
            json={"email": admin_email, "password": admin_password},
        )
        login_res.raise_for_status()
        admin_token = login_res.json()["tokens"]["access_token"]

        # 2. Provision concurrent users (60 Owners + 60 Renters + 25 Partners = 145 users)
        sem = asyncio.Semaphore(25)

        async def create_user(idx: int, role: str) -> dict[str, str]:
            async with sem:
                email = f"lt_{tag}_{role}_{idx}@example.com"
                payload: dict[str, object] = {
                    "email": email,
                    "password": "LoadTestPass123!",
                    "full_name": f"LT {role} {idx}",
                    "city": "Bengaluru",
                }
                if role == "partner":
                    payload.update(
                        {
                            "account_type": "DELIVERY_PARTNER",
                            "vehicle_type": "Two-Wheeler",
                            "vehicle_details": f"KA01LT{idx:03d}",
                            "service_area": "Bengaluru",
                            "contact_phone": f"+919988{idx:06d}",
                        }
                    )
                res = await client.post("/auth/register", json=payload)
                res.raise_for_status()
                data = res.json()
                uid = data["user"]["id"]
                if role == "partner":
                    dec = await client.patch(
                        f"/admin/delivery-partners/{uid}/status",
                        headers={"Authorization": f"Bearer {admin_token}"},
                        json={"approval_status": "APPROVED"},
                    )
                    dec.raise_for_status()
                return {"id": uid, "token": data["tokens"]["access_token"]}

        t_setup_start = time.perf_counter()
        owners, renters, partners = await asyncio.gather(
            asyncio.gather(*(create_user(i, "owner") for i in range(owners_count))),
            asyncio.gather(*(create_user(i, "renter") for i in range(renters_count))),
            asyncio.gather(*(create_user(i, "partner") for i in range(partners_count))),
        )

        # 3. Create 1 listing per owner (each listing gets 4-5 non-overlapping future windows)
        async def create_item(owner: dict[str, str], idx: int) -> str:
            async with sem:
                res = await client.post(
                    "/items",
                    headers={"Authorization": f"Bearer {owner['token']}"},
                    json={
                        "title": f"Load Camera Rig {idx}",
                        "description": "High-concurrency benchmark listing with delivery pickup.",
                        "category": "Cameras & Drones",
                        "condition_summary": "Excellent",
                        "daily_rate_paise": 120000,
                        "security_deposit_paise": 300000,
                        "latitude": 12.9716,
                        "longitude": 77.5946,
                        "city": "Bengaluru",
                        "allows_self_pickup": True,
                        "allows_delivery_pickup": True,
                        "allows_self_return": True,
                        "allows_delivery_return": False,
                    },
                )
                res.raise_for_status()
                return str(res.json()["id"])

        item_ids = await asyncio.gather(
            *(create_item(owners[i], i) for i in range(owners_count))
        )

        # 4. Create 250 confirmed rentals + accepted delivery jobs (each participant stays <= 9 jobs)
        async def create_delivery_job(j: int) -> dict[str, str]:
            async with sem:
                owner = owners[j % owners_count]
                renter = renters[(j + 1) % renters_count]
                partner = partners[j % partners_count]
                item_id = item_ids[j % owners_count]
                slot = j // owners_count
                start = datetime.now(UTC) + timedelta(days=5 + slot * 4)
                end = start + timedelta(days=2)

                neg = await client.post(
                    "/negotiations",
                    headers={"Authorization": f"Bearer {renter['token']}"},
                    json={
                        "item_id": item_id,
                        "start_at": start.isoformat(),
                        "end_at": end.isoformat(),
                        "pickup_mode": "DELIVERY",
                        "return_mode": "SELF",
                        "pickup_address": "MG Road, Bengaluru",
                        "delivery_address": "Indiranagar 12th Main",
                    },
                )
                neg.raise_for_status()
                conf = await client.post(
                    f"/negotiations/{neg.json()['id']}/accept",
                    headers={"Authorization": f"Bearer {owner['token']}"},
                )
                conf.raise_for_status()
                rental_id = conf.json()["rental"]["id"]
                jobs_res = await client.get(
                    f"/delivery/rentals/{rental_id}/jobs",
                    headers={"Authorization": f"Bearer {owner['token']}"},
                )
                jobs_res.raise_for_status()
                job_id = str(jobs_res.json()[0]["id"])
                acc = await client.post(
                    f"/delivery/jobs/{job_id}/accept",
                    headers={"Authorization": f"Bearer {partner['token']}"},
                )
                acc.raise_for_status()
                return {
                    "job_id": job_id,
                    "owner_token": owner["token"],
                    "owner_id": owner["id"],
                    "renter_token": renter["token"],
                }

        jobs = await asyncio.gather(*(create_delivery_job(j) for j in range(jobs_count)))
        setup_elapsed = round(time.perf_counter() - t_setup_start, 2)

        # 5. Concurrent Read Storm: 100 active users issuing continuous read requests
        all_users = owners + renters
        read_stats = PhaseStats()
        stop_reads = asyncio.Event()

        async def read_worker(user: dict[str, str], idx: int) -> None:
            endpoints = [
                ("/items?limit=12", False),
                (f"/users/{user['id']}/public-profile", False),
                ("/users/me/dashboard", True),
                ("/notifications?limit=20", True),
            ]
            step = idx
            while not stop_reads.is_set():
                path, needs_auth = endpoints[step % len(endpoints)]
                step += 1
                hdrs = {"Authorization": f"Bearer {user['token']}"} if needs_auth else {}
                t0 = time.perf_counter()
                try:
                    res = await client.get(path, headers=hdrs)
                    read_stats.record((time.perf_counter() - t0) * 1000, res.status_code == 200)
                except Exception:
                    read_stats.record((time.perf_counter() - t0) * 1000, False)
                await asyncio.sleep(0.05)

        t_read0 = time.perf_counter()
        read_tasks = [asyncio.create_task(read_worker(all_users[i], i)) for i in range(100)]
        await asyncio.sleep(read_duration_s)
        stop_reads.set()
        await asyncio.gather(*read_tasks)
        read_elapsed = time.perf_counter() - t_read0

        # 6. 500 Concurrent WebSocket Connections + 50+ msg/sec Chat Throughput across workers
        ws_pairs: list[tuple[str, str]] = []
        for job in jobs:
            ws_pairs.append((job["job_id"], job["owner_token"]))
            if len(ws_pairs) < ws_target:
                ws_pairs.append((job["job_id"], job["renter_token"]))
            if len(ws_pairs) >= ws_target:
                break

        ws_open_ok = 0
        ws_open_err = 0
        ws_connect_latencies: list[float] = []
        open_conns: list[websockets.ClientConnection] = []
        ws_sem = asyncio.Semaphore(50)

        async def open_ws(job_id: str, tok: str) -> None:
            nonlocal ws_open_ok, ws_open_err
            url = f"{ws_base}/chat/ws/jobs/{job_id}?token={tok}"
            async with ws_sem:
                t0 = time.perf_counter()
                try:
                    conn = await websockets.connect(url, open_timeout=15)
                    snap = json.loads(await asyncio.wait_for(conn.recv(), timeout=10))
                    if snap.get("type") == "chat_snapshot":
                        ws_connect_latencies.append((time.perf_counter() - t0) * 1000)
                        ws_open_ok += 1
                        open_conns.append(conn)
                    else:
                        await conn.close()
                        ws_open_err += 1
                except Exception:
                    ws_open_err += 1

        await asyncio.gather(*(open_ws(jid, tok) for jid, tok in ws_pairs))

        # Sustained chat message send burst (>= 50 msg/sec target) while 500 WSs are held open
        chat_stats = PhaseStats()
        stop_chat = asyncio.Event()

        async def chat_sender_worker(worker_idx: int) -> None:
            job = jobs[worker_idx % len(jobs)]
            seq = 0
            while not stop_chat.is_set():
                seq += 1
                tok = job["owner_token"] if seq % 2 == 0 else job["renter_token"]
                t0 = time.perf_counter()
                try:
                    res = await client.post(
                        f"/chat/jobs/{job['job_id']}/messages",
                        headers={"Authorization": f"Bearer {tok}"},
                        json={"body": f"Load check update #{worker_idx}-{seq}"},
                    )
                    chat_stats.record((time.perf_counter() - t0) * 1000, res.status_code == 201)
                except Exception:
                    chat_stats.record((time.perf_counter() - t0) * 1000, False)
                await asyncio.sleep(0.08)

        t_chat0 = time.perf_counter()
        chat_tasks = [asyncio.create_task(chat_sender_worker(i)) for i in range(40)]
        await asyncio.sleep(chat_duration_s)
        stop_chat.set()
        await asyncio.gather(*chat_tasks)
        chat_elapsed = time.perf_counter() - t_chat0

        # Cleanly close all open WebSocket connections
        await asyncio.gather(*(conn.close() for conn in open_conns), return_exceptions=True)

        # Fetch server observability metrics snapshot
        metrics_res = await client.get(
            "/admin/observability/metrics",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        metrics_snapshot = metrics_res.json() if metrics_res.status_code == 200 else {}

        return {
            "setup": {
                "users_created": len(owners) + len(renters) + len(partners),
                "delivery_jobs_created": len(jobs),
                "elapsed_s": setup_elapsed,
            },
            "concurrent_reads_100_users": read_stats.summarize(read_elapsed),
            "websocket_500_concurrency": {
                "target": len(ws_pairs),
                "connected_ok": ws_open_ok,
                "errors": ws_open_err,
                "handshake_p50_ms": percentile(sorted(ws_connect_latencies), 50),
                "handshake_p95_ms": percentile(sorted(ws_connect_latencies), 95),
                "handshake_p99_ms": percentile(sorted(ws_connect_latencies), 99),
            },
            "chat_throughput_under_ws_load": chat_stats.summarize(chat_elapsed),
            "server_observability": {
                "http": metrics_snapshot.get("http"),
                "database": metrics_snapshot.get("database"),
                "redis": metrics_snapshot.get("redis"),
                "websocket": metrics_snapshot.get("websocket"),
                "avg_read_ms": round(statistics.mean(read_stats.latencies_ms), 2)
                if read_stats.latencies_ms
                else 0.0,
            },
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="ANYTIME Scalability Load Test")
    parser.add_argument("--base-url", default="http://127.0.0.1:8002")
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--admin-password", required=True)
    args = parser.parse_args()

    report = asyncio.run(
        run_load_test(
            base_url=args.base_url,
            admin_email=args.admin_email,
            admin_password=args.admin_password,
        )
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
