import hashlib

import httpx

from config import Settings
from utils import setup_logger

log = setup_logger()


class MdcpError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.status = status
        self.code = code


class MdcpClient:
    """Client async buat Master Data Control Panel (lihat
    MasterDataControlPanel/docs/API.md). Dipakai worker.py buat narik file
    akun dari kategori 'extracted', bukan ngirim data (upload) - cuma
    list/download/move/confirm/delete yang dipakai di sini."""

    def __init__(self):
        if not Settings.MDCP_URL or not Settings.MDCP_API_KEY:
            raise RuntimeError(
                "MDCP_URL / MDCP_API_KEY belum diisi di .env - worker.py butuh itu."
            )
        self._base = Settings.MDCP_URL.rstrip("/") + "/api/v1"
        self._client = httpx.AsyncClient(
            base_url=self._base,
            headers={"X-API-Key": Settings.MDCP_API_KEY},
            timeout=httpx.Timeout(60.0, read=300.0),
        )

    async def close(self):
        await self._client.aclose()

    async def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        response = await self._client.request(method, path, **kwargs)
        if response.status_code < 400:
            return response
        try:
            error = response.json()["error"]
        except Exception:
            error = {"code": "HTTP_ERROR", "message": f"Status {response.status_code}"}
        raise MdcpError(response.status_code, error.get("code", "HTTP_ERROR"), error.get("message", ""))

    async def list_files(
        self, category: str, folder: str, page_size: int = 10, order: str = "oldest",
    ) -> list[dict]:
        response = await self._request(
            "GET", "/files",
            params={"category": category, "folder": folder, "order": order, "page_size": page_size},
        )
        return response.json()["items"]

    async def upload_file(
        self, content: bytes, filename: str, category: str, folder: str | None = None,
    ) -> dict:
        """Upload file .txt baru ke MDCP (POST /files, multipart). Dipakai
        buat broadcast file_master banned_hosting - BUKAN alur extract_random
        yang biasa (yang itu arahnya download, bukan upload)."""
        response = await self._request(
            "POST", "/files",
            data={"category": category, "folder": folder or ""},
            files={"file": (filename, content, "text/plain")},
        )
        return response.json()

    async def move_file(self, file_id: str, folder: str | None) -> dict:
        response = await self._request("PATCH", f"/files/{file_id}", json={"folder": folder})
        return response.json()

    async def delete_file(self, file_id: str) -> None:
        await self._request("DELETE", f"/files/{file_id}")

    async def download_file(self, file_id: str) -> tuple[bytes, str]:
        """Download isi file, verifikasi checksum terhadap header server.
        Return (isi_file, transfer_id). Raise MdcpError/ValueError kalau
        checksum tidak cocok (file rusak saat transfer)."""
        response = await self._request("GET", f"/files/{file_id}/download")
        transfer_id = response.headers["X-Transfer-ID"]
        content = response.content
        digest = hashlib.sha256(content).hexdigest()
        expected = response.headers.get("X-Checksum-SHA256")
        if expected and digest != expected:
            await self.fail_transfer(transfer_id, "Checksum tidak cocok, file rusak saat transfer")
            raise ValueError(f"Checksum file {file_id} tidak cocok")
        return content, transfer_id

    async def confirm_transfer(self, transfer_id: str, content: bytes) -> None:
        digest = hashlib.sha256(content).hexdigest()
        await self._request("POST", f"/transfers/{transfer_id}/confirm", json={"sha256": digest})

    async def fail_transfer(self, transfer_id: str, reason: str) -> None:
        try:
            await self._request("POST", f"/transfers/{transfer_id}/fail", json={"reason": reason[:300]})
        except MdcpError as e:
            log.debug("Gagal lapor fail transfer %s: %s", transfer_id, e)
