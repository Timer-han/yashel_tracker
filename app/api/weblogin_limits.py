from collections import deque
from ipaddress import IPv4Address, IPv6Address, ip_address
from math import ceil
from time import monotonic

from fastapi import Request

from ..core.config import config


class WebLoginLimits:
    """Sliding limits shared by code verifications in this API process."""

    WINDOW_SECONDS = 600
    CLIENT_LIMIT = 8
    TOTAL_LIMIT = 120

    def __init__(self) -> None:
        self._attempts: deque[tuple[float, str]] = deque()
        self._by_client: dict[str, deque[float]] = {}

    def retry_after(self, request: Request) -> int:
        now = monotonic()
        cutoff = now - self.WINDOW_SECONDS
        while self._attempts and self._attempts[0][0] <= cutoff:
            _, expired_client = self._attempts.popleft()
            client_attempts = self._by_client[expired_client]
            client_attempts.popleft()
            if not client_attempts:
                del self._by_client[expired_client]

        client = _client_key(request)
        client_attempts = self._by_client.get(client)
        retry_at = now
        if client_attempts and len(client_attempts) >= self.CLIENT_LIMIT:
            retry_at = client_attempts[0] + self.WINDOW_SECONDS
        if len(self._attempts) >= self.TOTAL_LIMIT:
            retry_at = max(retry_at, self._attempts[0][0] + self.WINDOW_SECONDS)
        if retry_at > now:
            return ceil(retry_at - now)

        if client_attempts is None:
            client_attempts = self._by_client[client] = deque()
        client_attempts.append(now)
        self._attempts.append((now, client))
        return 0


def _client_key(request: Request) -> str:
    host = request.client.host if request.client else ""
    if config.TRUST_WEBLOGIN_CLIENT_IP:
        # Enable only when the private web service is reached through the proxy
        # that overwrites this header on every public request.
        host = request.headers.get("X-Yashel-Client-IP", host)
    try:
        address = ip_address(host)
    except ValueError:
        return "unknown"
    if isinstance(address, IPv4Address):
        return str(address)
    if address.ipv4_mapped is not None:
        return str(address.ipv4_mapped)
    return str(IPv6Address(int(address) & (2**128 - 2**64)))
