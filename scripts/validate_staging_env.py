#!/usr/bin/env python3
"""Pre-flight validator for ANYTIME staging/production environment files (never prints secrets)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import urlparse


def _parse_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def validate_env(env: dict[str, str]) -> list[str]:
    errors: list[str] = []

    app_env = env.get("APP_ENV", "").lower()
    if app_env not in {"staging", "production"}:
        errors.append("APP_ENV must be 'staging' or 'production'.")

    if env.get("EXPOSE_DEV_OTP", "").lower() != "false":
        errors.append("EXPOSE_DEV_OTP must be explicitly set to 'false'.")

    jwt = env.get("JWT_SECRET_KEY", "")
    if len(jwt) < 32 or "replace" in jwt.lower() or "<" in jwt:
        errors.append("JWT_SECRET_KEY must be >= 32 characters and non-placeholder.")

    s3_secret = env.get("STORAGE_SECRET_KEY", "")
    if not s3_secret or s3_secret == "minioadmin" or "replace" in s3_secret.lower() or "<" in s3_secret:
        errors.append("STORAGE_SECRET_KEY must be non-default and non-placeholder.")

    for req_key in ("DATABASE_URL", "REDIS_URL", "STORAGE_ENDPOINT", "STORAGE_PUBLIC_ENDPOINT", "STORAGE_ACCESS_KEY"):
        val = env.get(req_key, "")
        if not val or "<" in val or "replace" in val.lower():
            errors.append(f"{req_key} must be populated with a real non-placeholder value.")

    ua = env.get("NOMINATIM_USER_AGENT", "")
    if ".local" in ua.lower() or not ua:
        errors.append("NOMINATIM_USER_AGENT must identify Anytime with an official email (not .local).")

    for host_key in ("WEB_HOST", "DELIVERY_HOST", "ADMIN_HOST", "API_HOST"):
        host = env.get(host_key, "")
        if not host or "<" in host:
            errors.append(f"{host_key} must resolve to a real staging/domain hostname (not placeholder).")

    cors_items = [c.strip() for c in env.get("CORS_ORIGINS", "").split(",") if c.strip()]
    if not cors_items:
        errors.append("CORS_ORIGINS must define explicit HTTPS origins.")
    cors_hosts: set[str] = set()
    for origin in cors_items:
        parsed = urlparse(origin)
        if parsed.scheme != "https" and parsed.hostname not in {"localhost", "127.0.0.1"}:
            errors.append(f"CORS origin '{origin}' must use https:// outside localhost.")
        if "<" in origin:
            errors.append(f"CORS origin '{origin}' contains unresolved placeholder.")
        if parsed.hostname:
            cors_hosts.add(parsed.hostname)

    for expected_key in ("WEB_HOST", "DELIVERY_HOST", "ADMIN_HOST"):
        expected_host = env.get(expected_key, "").strip()
        if expected_host and "<" not in expected_host and expected_host not in cors_hosts:
            errors.append(f"CORS_ORIGINS must include '{expected_key}' ({expected_host}).")

    api_pub = env.get("NEXT_PUBLIC_API_BASE_URL", "")
    if not api_pub or "<" in api_pub:
        errors.append("NEXT_PUBLIC_API_BASE_URL must be populated without placeholders.")
    else:
        parsed_api = urlparse(api_pub)
        if parsed_api.scheme != "https" and parsed_api.hostname not in {"localhost", "127.0.0.1"}:
            errors.append("NEXT_PUBLIC_API_BASE_URL must use https:// outside localhost.")
        api_host = env.get("API_HOST", "").strip()
        if api_host and "<" not in api_host and parsed_api.hostname != api_host:
            errors.append(f"NEXT_PUBLIC_API_BASE_URL host ({parsed_api.hostname}) must match API_HOST ({api_host}).")

    try:
        workers = int(env.get("UVICORN_WORKERS", "2"))
        pool = int(env.get("DB_POOL_SIZE", "5"))
        overflow = int(env.get("DB_MAX_OVERFLOW", "5"))
        max_conns = int(env.get("MAX_DB_CONNECTIONS", "25"))
        budget = (pool + overflow) * workers
        if budget > max_conns:
            errors.append(
                f"DB pool budget ({pool}+{overflow})*{workers}={budget} exceeds MAX_DB_CONNECTIONS={max_conns}."
            )
    except ValueError:
        errors.append("UVICORN_WORKERS, DB_POOL_SIZE, DB_MAX_OVERFLOW, and MAX_DB_CONNECTIONS must be integers.")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Anytime staging/prod env config.")
    parser.add_argument("env_file", type=Path, help="Path to .env.staging or .env.prod")
    args = parser.parse_args()
    if not args.env_file.exists():
        print(f"ERROR: file not found: {args.env_file}", file=sys.stderr)
        return 2
    errs = validate_env(_parse_env(args.env_file))
    if errs:
        print("ENV VALIDATION FAILED:")
        for e in errs:
            print(f"  - {e}")
        return 1
    print("ENV VALIDATION PASSED (zero secrets printed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
