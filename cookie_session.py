from dataclasses import dataclass, field
from typing import Dict, Optional
import httpx


@dataclass
class CookieSession:
    raw_cookie: str
    user_agent: str = (
        "Mozilla/5.0 (Linux; Android 14; SM-A155M) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Mobile Safari/537.36"
    )
    timeout: float = 15.0
    extra_headers: Dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.raw_cookie = self._clean_cookie(self.raw_cookie)

    @staticmethod
    def _clean_cookie(cookie_str: str) -> str:
        lines = [line.strip() for line in (cookie_str or "").splitlines() if line.strip()]
        return "; ".join(lines)

    def build_headers(self) -> Dict[str, str]:
        headers = {
            "Cookie": self.raw_cookie,
            "User-Agent": self.user_agent,
            "Accept": "application/json, text/plain, */*",
        }
        headers.update(self.extra_headers)
        return headers

    def is_valid_format(self) -> bool:
        return "=" in self.raw_cookie and len(self.raw_cookie) >= 5

    def create_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            headers=self.build_headers(),
            timeout=self.timeout,
            follow_redirects=True,
        )

    async def probe_url(self, url: str) -> Dict[str, Optional[object]]:
        if not self.is_valid_format():
            return {
                "ok": False,
                "status_code": None,
                "reason": "Formato de cookie vacío o sin '='",
                "final_url": url,
            }

        async with self.create_client() as client:
            response = await client.get(url)
            return {
                "ok": response.status_code < 400,
                "status_code": response.status_code,
                "reason": response.reason_phrase,
                "final_url": str(response.url),
            }
