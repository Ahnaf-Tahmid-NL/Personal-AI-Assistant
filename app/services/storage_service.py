from urllib.parse import quote, urlparse

import httpx

from app.core.config import settings


class StorageUploadError(Exception):
    pass


class SupabaseStorageService:
    """Uploads files to Supabase Object Storage via REST API."""

    def __init__(self) -> None:
        raw_url = settings.SUPABASE_API_URL.rstrip("/")
        parsed = urlparse(raw_url)
        # Ensure we always use the project origin even if SUPABASE_API_URL
        # includes a path suffix like /rest/v1 or /storage/v1.
        self.base_url = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else raw_url
        self.api_key = settings.SUPABASE_API_KEY
        self.bucket = settings.SUPABASE_STORAGE_BUCKET

    async def upload_file(
        self,
        object_path: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        safe_path = quote(object_path.lstrip("/"), safe="/")
        url = f"{self.base_url}/storage/v1/object/{self.bucket}/{safe_path}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "apikey": self.api_key,
            "Content-Type": content_type,
            "x-upsert": "true",
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, content=content, headers=headers)

        if response.status_code not in (200, 201):
            raise StorageUploadError(
                f"Failed to upload file to Supabase storage "
                f"({response.status_code}): {response.text}"
            )

        return f"{self.bucket}/{object_path}"

    async def download_file(self, stored_path: str) -> bytes:
        # stored_path is formatted as "{bucket}/{object_path}"
        prefix = f"{self.bucket}/"
        object_path = (
            stored_path[len(prefix):]
            if stored_path.startswith(prefix)
            else stored_path.lstrip("/")
        )
        safe_path = quote(object_path, safe="/")
        url = f"{self.base_url}/storage/v1/object/{self.bucket}/{safe_path}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "apikey": self.api_key,
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(url, headers=headers)

        if response.status_code != 200:
            raise StorageUploadError(
                f"Failed to download file from Supabase storage "
                f"({response.status_code}): {response.text}"
            )

        return response.content
