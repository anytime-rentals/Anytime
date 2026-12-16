import hashlib
import hmac
import io
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from urllib.parse import quote, urlparse

import httpx
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import Settings
from app.core.exceptions import AnytimeError

_initialized_buckets: set[str] = set()

_MIME_TO_PILLOW_FORMATS = {
    "image/jpeg": {"JPEG"},
    "image/jpg": {"JPEG"},
    "image/png": {"PNG"},
    "image/webp": {"WEBP"},
}


def validate_image_bytes(
    content: bytes,
    *,
    expected_mime: str | None = None,
    max_bytes: int = 10 * 1024 * 1024,
) -> tuple[str, int, int]:
    """Validate image signature, dimensions, and size using Pillow (prevents MIME spoofing)."""
    if not content:
        raise AnytimeError(
            code="EMPTY_FILE",
            message="Uploaded image file is empty.",
            status_code=422,
        )
    if len(content) > max_bytes:
        raise AnytimeError(
            code="FILE_TOO_LARGE",
            message="Uploaded image exceeds maximum allowed size.",
            status_code=413,
        )
    try:
        with Image.open(io.BytesIO(content)) as img:
            img.verify()
        with Image.open(io.BytesIO(content)) as img2:
            fmt = (img2.format or "").upper()
            width, height = img2.size
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise AnytimeError(
            code="INVALID_IMAGE_SIGNATURE",
            message="Uploaded bytes do not form a valid image.",
            status_code=422,
        ) from exc

    if fmt not in {"JPEG", "PNG", "WEBP"}:
        raise AnytimeError(
            code="UNSUPPORTED_IMAGE_FORMAT",
            message="Only JPEG, PNG, and WEBP image files are permitted.",
            status_code=415,
        )
    if expected_mime:
        allowed_formats = _MIME_TO_PILLOW_FORMATS.get(expected_mime.lower().strip())
        if allowed_formats and fmt not in allowed_formats:
            raise AnytimeError(
                code="MIME_SIGNATURE_MISMATCH",
                message="Uploaded image bytes do not match declared MIME type.",
                status_code=422,
            )
    if width <= 0 or height <= 0 or width > 12000 or height > 12000:
        raise AnytimeError(
            code="INVALID_IMAGE_DIMENSIONS",
            message="Image dimensions are out of supported bounds.",
            status_code=422,
        )
    normalized_mime = (
        "image/jpeg" if fmt == "JPEG" else "image/png" if fmt == "PNG" else "image/webp"
    )
    return normalized_mime, width, height


def generate_image_thumbnail(
    content: bytes,
    *,
    max_size: tuple[int, int] = (480, 480),
) -> bytes:
    """Generate a stripped, orientation-safe JPEG thumbnail for listing/profile cards."""
    with Image.open(io.BytesIO(content)) as img:
        oriented = ImageOps.exif_transpose(img)
        rgb = oriented.convert("RGB")
        rgb.thumbnail(max_size)
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=82, optimize=True)
        return buf.getvalue()


def strip_image_exif(content: bytes, *, normalized_mime: str | None = None) -> bytes:
    """Re-encode image without EXIF/GPS metadata while applying safe orientation."""
    with Image.open(io.BytesIO(content)) as img:
        fmt = (img.format or "").upper()
        oriented = ImageOps.exif_transpose(img)
        target_fmt = fmt
        if normalized_mime == "image/jpeg":
            target_fmt = "JPEG"
        elif normalized_mime == "image/png":
            target_fmt = "PNG"
        elif normalized_mime == "image/webp":
            target_fmt = "WEBP"
        if target_fmt not in {"JPEG", "PNG", "WEBP"}:
            target_fmt = "JPEG"

        buf = io.BytesIO()
        if target_fmt == "JPEG":
            clean = oriented.convert("RGB")
            clean.save(buf, format="JPEG", quality=90, optimize=True)
        elif target_fmt == "PNG":
            clean = (
                oriented.convert("RGBA")
                if oriented.mode in {"RGBA", "LA", "P"}
                else oriented.convert("RGB")
            )
            clean.save(buf, format="PNG", optimize=True)
        else:
            clean = (
                oriented.convert("RGBA")
                if "A" in oriented.getbands()
                else oriented.convert("RGB")
            )
            clean.save(buf, format="WEBP", quality=90)
        return buf.getvalue()


def validate_media_magic_bytes(content: bytes, *, mime_type: str) -> None:
    """Verify uploaded file signature matches declared MIME type (blocks HTML/SVG/EXE spoofing)."""
    if not content:
        raise AnytimeError(
            code="EMPTY_FILE",
            message="Uploaded media file is empty.",
            status_code=422,
        )
    head = content[:64]
    head_lower = head.lstrip().lower()
    if (
        head_lower.startswith((b"<html", b"<!doctype", b"<script", b"<svg", b"<?xml"))
        or head.startswith((b"MZ", b"\x7fELF", b"#!/"))
    ):
        raise AnytimeError(
            code="INVALID_FILE_SIGNATURE",
            message="Active scripts, markup, or executable signatures are prohibited.",
            status_code=422,
        )
    normalized = mime_type.lower().strip()
    valid = False
    if normalized in ("image/jpeg", "image/jpg"):
        valid = content.startswith(b"\xff\xd8\xff")
    elif normalized == "image/png":
        valid = content.startswith(b"\x89PNG\r\n\x1a\n")
    elif normalized == "image/webp":
        valid = len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    elif normalized == "application/pdf":
        valid = content.startswith(b"%PDF-")
    elif normalized in ("video/mp4", "video/quicktime"):
        valid = b"ftyp" in content[:32] or b"moov" in content[:64] or b"mdat" in content[:64]
    elif normalized == "video/webm":
        valid = content.startswith(b"\x1a\x45\xdf\xa3")
    if not valid:
        raise AnytimeError(
            code="INVALID_FILE_SIGNATURE",
            message="Uploaded file bytes do not match the declared media signature.",
            status_code=422,
        )


@dataclass(frozen=True)
class PresignedUrlResult:
    """Short-lived signed storage URL paired with exact expiration timestamp."""

    url: str
    expires_at: datetime
    method: str
    required_headers: dict[str, str]


@dataclass(frozen=True)
class StorageObjectStat:
    """Verified object metadata retrieved directly from object storage."""

    object_key: str
    content_length: int
    content_type: str | None


class StorageProviderProtocol(Protocol):
    """Pluggable object storage provider interface (MinIO dev & AWS S3 prod)."""

    def ensure_private_bucket(self) -> None: ...

    def generate_presigned_upload_url(
        self,
        *,
        object_key: str,
        content_type: str,
        expires_seconds: int,
    ) -> PresignedUrlResult: ...

    def generate_presigned_download_url(
        self,
        *,
        object_key: str,
        expires_seconds: int,
    ) -> PresignedUrlResult: ...

    def head_object(self, *, object_key: str) -> StorageObjectStat | None: ...

    def put_object_bytes(
        self,
        *,
        object_key: str,
        content: bytes,
        content_type: str,
    ) -> None: ...

    def delete_object(self, *, object_key: str) -> None: ...

    def get_object_bytes(self, *, object_key: str) -> tuple[bytes, str] | None: ...


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _sigv4_signing_key(secret_key: str, date_stamp: str, region: str, service: str = "s3") -> bytes:
    k_date = _hmac_sha256(f"AWS4{secret_key}".encode(), date_stamp)
    k_region = _hmac_sha256(k_date, region)
    k_service = _hmac_sha256(k_region, service)
    return _hmac_sha256(k_service, "aws4_request")


class S3MinioStorageProvider:
    """Pure-Python AWS Signature V4 S3-compatible provider verified against MinIO."""

    def __init__(
        self,
        *,
        endpoint: str,
        public_endpoint: str | None,
        bucket: str,
        access_key: str,
        secret_key: str,
        region: str = "us-east-1",
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.public_endpoint = (public_endpoint or endpoint).rstrip("/")
        self.bucket = bucket
        self.access_key = access_key
        self.secret_key = secret_key
        self.region = region

    def _presign(
        self,
        *,
        method: str,
        object_key: str,
        expires_seconds: int,
        base_url: str,
    ) -> PresignedUrlResult:
        now = datetime.now(UTC)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")
        parsed = urlparse(base_url)
        host = parsed.netloc
        canonical_uri = f"/{quote(self.bucket, safe='')}/{quote(object_key.lstrip('/'), safe='/')}"
        credential_scope = f"{date_stamp}/{self.region}/s3/aws4_request"

        query_params = [
            ("X-Amz-Algorithm", "AWS4-HMAC-SHA256"),
            ("X-Amz-Credential", f"{self.access_key}/{credential_scope}"),
            ("X-Amz-Date", amz_date),
            ("X-Amz-Expires", str(expires_seconds)),
            ("X-Amz-SignedHeaders", "host"),
        ]
        query_params.sort(key=lambda pair: pair[0])
        canonical_querystring = "&".join(
            f"{quote(k, safe='~')}={quote(v, safe='~')}" for k, v in query_params
        )
        canonical_headers = f"host:{host}\n"
        canonical_request = "\n".join(
            [
                method,
                canonical_uri,
                canonical_querystring,
                canonical_headers,
                "host",
                "UNSIGNED-PAYLOAD",
            ]
        )
        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                credential_scope,
                hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
            ]
        )
        signing_key = _sigv4_signing_key(self.secret_key, date_stamp, self.region)
        signature = hmac.new(
            signing_key, string_to_sign.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        signed_url = (
            f"{base_url}{canonical_uri}?{canonical_querystring}"
            f"&X-Amz-Signature={signature}"
        )
        return PresignedUrlResult(
            url=signed_url,
            expires_at=now + timedelta(seconds=expires_seconds),
            method=method,
            required_headers={},
        )

    def _signed_headers(
        self,
        *,
        method: str,
        canonical_uri: str,
        payload_bytes: bytes = b"",
    ) -> dict[str, str]:
        now = datetime.now(UTC)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")
        host = urlparse(self.endpoint).netloc
        payload_hash = hashlib.sha256(payload_bytes).hexdigest()
        canonical_headers = (
            f"host:{host}\n"
            f"x-amz-content-sha256:{payload_hash}\n"
            f"x-amz-date:{amz_date}\n"
        )
        signed_headers = "host;x-amz-content-sha256;x-amz-date"
        canonical_request = "\n".join(
            [method, canonical_uri, "", canonical_headers, signed_headers, payload_hash]
        )
        credential_scope = f"{date_stamp}/{self.region}/s3/aws4_request"
        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                credential_scope,
                hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
            ]
        )
        signing_key = _sigv4_signing_key(self.secret_key, date_stamp, self.region)
        signature = hmac.new(
            signing_key, string_to_sign.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        authorization = (
            f"AWS4-HMAC-SHA256 Credential={self.access_key}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        )
        return {
            "x-amz-content-sha256": payload_hash,
            "x-amz-date": amz_date,
            "Authorization": authorization,
        }

    def ensure_private_bucket(self) -> None:
        """Ensure private bucket exists once per process without public read ACL."""
        cache_key = f"{self.endpoint}:{self.bucket}"
        if cache_key in _initialized_buckets:
            return
        bucket_uri = f"/{quote(self.bucket, safe='')}"
        try:
            head_headers = self._signed_headers(method="HEAD", canonical_uri=bucket_uri)
            res = httpx.head(f"{self.endpoint}{bucket_uri}", headers=head_headers, timeout=5.0)
            if res.status_code == 404:
                put_headers = self._signed_headers(method="PUT", canonical_uri=bucket_uri)
                create_res = httpx.put(
                    f"{self.endpoint}{bucket_uri}", headers=put_headers, timeout=5.0
                )
                if create_res.status_code not in (200, 204, 409):
                    raise AnytimeError(
                        code="STORAGE_UNAVAILABLE",
                        message="Unable to initialize private media bucket.",
                        status_code=503,
                    )
            _initialized_buckets.add(cache_key)
        except httpx.HTTPError as exc:
            raise AnytimeError(
                code="STORAGE_UNAVAILABLE",
                message="Object storage service is unreachable.",
                status_code=503,
            ) from exc

    def generate_presigned_upload_url(
        self,
        *,
        object_key: str,
        content_type: str,
        expires_seconds: int,
    ) -> PresignedUrlResult:
        res = self._presign(
            method="PUT",
            object_key=object_key,
            expires_seconds=expires_seconds,
            base_url=self.public_endpoint,
        )
        return PresignedUrlResult(
            url=res.url,
            expires_at=res.expires_at,
            method="PUT",
            required_headers={"Content-Type": content_type},
        )

    def generate_presigned_download_url(
        self,
        *,
        object_key: str,
        expires_seconds: int,
    ) -> PresignedUrlResult:
        return self._presign(
            method="GET",
            object_key=object_key,
            expires_seconds=expires_seconds,
            base_url=self.public_endpoint,
        )

    def head_object(self, *, object_key: str) -> StorageObjectStat | None:
        canonical_uri = f"/{quote(self.bucket, safe='')}/{quote(object_key.lstrip('/'), safe='/')}"
        headers = self._signed_headers(method="HEAD", canonical_uri=canonical_uri)
        try:
            res = httpx.head(f"{self.endpoint}{canonical_uri}", headers=headers, timeout=5.0)
        except httpx.HTTPError as exc:
            raise AnytimeError(
                code="STORAGE_UNAVAILABLE",
                message="Unable to verify uploaded file with storage service.",
                status_code=503,
            ) from exc
        if res.status_code == 404:
            return None
        if res.status_code != 200:
            raise AnytimeError(
                code="STORAGE_ERROR",
                message="Failed to inspect uploaded media metadata.",
                status_code=502,
            )
        return StorageObjectStat(
            object_key=object_key,
            content_length=int(res.headers.get("content-length", "0")),
            content_type=res.headers.get("content-type"),
        )

    def put_object_bytes(
        self,
        *,
        object_key: str,
        content: bytes,
        content_type: str,
    ) -> None:
        canonical_uri = f"/{quote(self.bucket, safe='')}/{quote(object_key.lstrip('/'), safe='/')}"
        headers = self._signed_headers(
            method="PUT",
            canonical_uri=canonical_uri,
            payload_bytes=content,
        )
        headers["Content-Type"] = content_type
        try:
            res = httpx.put(
                f"{self.endpoint}{canonical_uri}",
                headers=headers,
                content=content,
                timeout=10.0,
            )
        except httpx.HTTPError as exc:
            raise AnytimeError(
                code="STORAGE_UNAVAILABLE",
                message="Failed to upload evidence object to storage.",
                status_code=503,
            ) from exc
        if res.status_code not in (200, 201, 204):
            raise AnytimeError(
                code="STORAGE_UPLOAD_FAILED",
                message="Object storage rejected the upload.",
                status_code=502,
            )

    def delete_object(self, *, object_key: str) -> None:
        canonical_uri = f"/{quote(self.bucket, safe='')}/{quote(object_key.lstrip('/'), safe='/')}"
        headers = self._signed_headers(method="DELETE", canonical_uri=canonical_uri)
        try:
            httpx.delete(f"{self.endpoint}{canonical_uri}", headers=headers, timeout=5.0)
        except httpx.HTTPError:
            return

    def get_object_bytes(self, *, object_key: str) -> tuple[bytes, str] | None:
        canonical_uri = f"/{quote(self.bucket, safe='')}/{quote(object_key.lstrip('/'), safe='/')}"
        headers = self._signed_headers(method="GET", canonical_uri=canonical_uri)
        try:
            res = httpx.get(
                f"{self.endpoint}{canonical_uri}", headers=headers, timeout=10.0
            )
        except httpx.HTTPError as exc:
            raise AnytimeError(
                code="STORAGE_UNAVAILABLE",
                message="Unable to load media object from storage.",
                status_code=503,
            ) from exc
        if res.status_code == 404:
            return None
        if res.status_code != 200:
            raise AnytimeError(
                code="STORAGE_ERROR",
                message="Failed to fetch media object from storage.",
                status_code=502,
            )
        return res.content, res.headers.get("content-type", "application/octet-stream")


class InMemoryStorageProvider:
    """Deterministic local/test object store implementing StorageProviderProtocol."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    def ensure_private_bucket(self) -> None:
        return

    def generate_presigned_upload_url(
        self,
        *,
        object_key: str,
        content_type: str,
        expires_seconds: int,
    ) -> PresignedUrlResult:
        now = datetime.now(UTC)
        expires_at = now + timedelta(seconds=expires_seconds)
        return PresignedUrlResult(
            url=f"memory://anytime-media/{object_key}?expires={int(expires_at.timestamp())}",
            expires_at=expires_at,
            method="PUT",
            required_headers={"Content-Type": content_type},
        )

    def generate_presigned_download_url(
        self,
        *,
        object_key: str,
        expires_seconds: int,
    ) -> PresignedUrlResult:
        now = datetime.now(UTC)
        expires_at = now + timedelta(seconds=expires_seconds)
        return PresignedUrlResult(
            url=f"memory://anytime-media/{object_key}?download=1&expires={int(expires_at.timestamp())}",
            expires_at=expires_at,
            method="GET",
            required_headers={},
        )

    def head_object(self, *, object_key: str) -> StorageObjectStat | None:
        item = self.objects.get(object_key)
        if item is None:
            return None
        content, content_type = item
        return StorageObjectStat(
            object_key=object_key,
            content_length=len(content),
            content_type=content_type,
        )

    def put_object_bytes(
        self,
        *,
        object_key: str,
        content: bytes,
        content_type: str,
    ) -> None:
        self.objects[object_key] = (content, content_type)

    def delete_object(self, *, object_key: str) -> None:
        self.objects.pop(object_key, None)

    def get_object_bytes(self, *, object_key: str) -> tuple[bytes, str] | None:
        return self.objects.get(object_key)


_SHARED_TEST_STORE = InMemoryStorageProvider()


def get_storage_provider(settings: Settings) -> StorageProviderProtocol:
    """Resolve configured storage backend without exposing credentials."""
    if settings.storage_backend_mode == "memory":
        return _SHARED_TEST_STORE
    return S3MinioStorageProvider(
        endpoint=settings.storage_endpoint,
        public_endpoint=settings.storage_public_endpoint,
        bucket=settings.storage_bucket,
        access_key=settings.storage_access_key,
        secret_key=settings.storage_secret_key,
        region=settings.storage_region,
    )
