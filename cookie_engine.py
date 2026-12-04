from dataclasses import dataclass, field
from typing import Dict, List, Optional
from urllib.parse import urlparse

from cookie_session import CookieSession


@dataclass
class CookieCheckResult:
    name: str
    valid: bool
    status_code: Optional[int]
    final_url: str
    detail: str


@dataclass
class CookieEngine:
    default_target_url: str = "https://httpbin.org/cookies"
    default_headers: Dict[str, str] = field(default_factory=dict)

    @staticmethod
    def parse_cookie_entries(raw_text: str) -> Dict[str, str]:
        entries: Dict[str, str] = {}
        cleaned = CookieSession._clean_cookie(raw_text)
        for part in cleaned.split(";"):
            item = part.strip()
            if not item or "=" not in item:
                continue
            key, value = item.split("=", 1)
            key = key.strip()
            value = value.strip()
            if key:
                entries[key] = value
        return entries

    @staticmethod
    def validate_target_url(url: str) -> str:
        target = (url or "").strip()
        if not target:
            raise ValueError("La URL de destino no puede estar vacía.")
        parsed = urlparse(target)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("La URL de destino debe empezar con http:// o https://.")
        return target

    async def check_cookie(
        self,
        raw_cookie: str,
        target_url: Optional[str] = None,
        label: str = "Cookie #1",
    ) -> CookieCheckResult:
        url = self.validate_target_url(target_url or self.default_target_url)
        entries = self.parse_cookie_entries(raw_cookie)
        session = CookieSession(
            raw_cookie=raw_cookie,
            extra_headers=self.default_headers,
        )

        if not session.is_valid_format() or not entries:
            return CookieCheckResult(
                name=label,
                valid=False,
                status_code=None,
                final_url=url,
                detail="Cookie inválida o sin pares clave=valor.",
            )

        try:
            probe = await session.probe_url(url)
            status = probe.get("status_code")
            final_url = str(probe.get("final_url") or url)
            ok = bool(probe.get("ok"))
            reason = str(probe.get("reason") or "")
            keys_preview = ", ".join(list(entries.keys())[:4])

            return CookieCheckResult(
                name=label,
                valid=ok,
                status_code=status if isinstance(status, int) else None,
                final_url=final_url,
                detail=f"Claves: [{keys_preview}] | HTTP {status} ({reason})",
            )
        except Exception as exc:
            return CookieCheckResult(
                name=label,
                valid=False,
                status_code=None,
                final_url=url,
                detail=f"Error de conexión: {exc}",
            )

    async def check_batch(
        self,
        cookies: List[str],
        target_url: Optional[str] = None,
    ) -> List[CookieCheckResult]:
        results: List[CookieCheckResult] = []
        for idx, raw in enumerate(cookies, start=1):
            if not (raw or "").strip():
                continue
            res = await self.check_cookie(
                raw_cookie=raw,
                target_url=target_url,
                label=f"Cookie #{idx}",
            )
            results.append(res)
        return results
