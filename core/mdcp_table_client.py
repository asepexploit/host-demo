import httpx

from config import Settings
from utils import setup_logger

log = setup_logger()

# success dan success_sepertinya dikirim ke 2 TABEL BERBEDA di MDCP - karena
# di sistem "Tabel Data Host" MDCP, 1 API key cuma menunjuk ke 1 tabel
# tujuan (lihat MasterDataControlPanel/docs/API.md bagian "Tabel Data Host").
# Key di sini KHUSUS pasangan Mode Random (sama persis dengan yang dipakai
# project Host untuk "Worker MDCP Random") - supaya hasil project ini
# tidak pernah kecampur dengan hasil Mode Target project Host.
_STATUS_KEY_SETTING = {
    "success": "MDCP_TABLE_API_KEY_SUCCESS_RANDOM",
    "success_sepertinya": "MDCP_TABLE_API_KEY_SEPERTINYA_RANDOM",
}


class TableResultClient:
    """Titip baris {url, user, password} ke Tabel Data Host MDCP begitu 1 akun
    selesai dengan status success/success_sepertinya - TAMBAHAN di luar
    penyimpanan file lokal (data/hasil/*), BUKAN pengganti.

    Kalau MDCP_URL kosong atau key tabel yang bersangkutan kosong, status
    itu otomatis dilewati (diam, tidak dianggap error). Kalau requestnya
    sendiri gagal (network/API error), cuma dicatat warning di log - TIDAK
    PERNAH melempar exception ke pemanggil, supaya kegagalan titip data ini
    tidak pernah menggagalkan proses login yang sedang berjalan."""

    def __init__(self):
        self._clients: dict[str, httpx.AsyncClient] = {}
        if not Settings.MDCP_TABLE_ENABLED or not Settings.MDCP_URL:
            return
        base = Settings.MDCP_URL.rstrip("/") + "/api/v1"
        for status, setting_name in _STATUS_KEY_SETTING.items():
            key = getattr(Settings, setting_name, "")
            if key:
                self._clients[status] = httpx.AsyncClient(
                    base_url=base,
                    headers={"X-API-Key": key},
                    timeout=httpx.Timeout(15.0, read=30.0),
                )

    @property
    def enabled(self) -> bool:
        return bool(self._clients)

    async def push(self, status: str, url: str, username: str, password: str) -> None:
        client = self._clients.get(status)
        if client is None:
            return
        try:
            response = await client.post(
                "/tables/rows", json={"rows": [{"url": url, "user": username, "password": password}]},
            )
            if response.status_code >= 400:
                log.warning(
                    "Gagal titip baris ke Tabel Data Host MDCP (%s): status %d - %s",
                    status, response.status_code, response.text[:200],
                )
        except Exception as e:
            log.warning("Gagal titip baris ke Tabel Data Host MDCP (%s): %s", status, e)

    async def close(self) -> None:
        for client in self._clients.values():
            try:
                await client.aclose()
            except Exception:
                pass
