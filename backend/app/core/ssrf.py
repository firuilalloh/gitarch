"""Strict Anti-SSRF validator for outgoing HTTPS webhooks (Tool #8)."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from fastapi import HTTPException, status

_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata",
        "instance-data",
    }
)


_CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")
_NAT64_WELL_KNOWN_PREFIX = ipaddress.ip_network("64:ff9b::/96")
_ALLOWED_HTTPS_PORTS = frozenset({443, 8443})


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        elif ip in _NAT64_WELL_KNOWN_PREFIX:
            # Unwrap RFC 6052 NAT64 synthesized address so public IPv4 targets work on IPv6-only ISPs
            # while NAT64-wrapped loopback/private/metadata IPs (e.g. 64:ff9b::127.0.0.1) stay strictly blocked.
            ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    if isinstance(ip, ipaddress.IPv4Address) and ip in _CGNAT_NETWORK:
        return True
    return (
        not ip.is_global
        or ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_webhook_url(raw_url: str, *, resolve_dns: bool = True) -> tuple[str, str]:
    """Validate an external webhook URL against SSRF and return (clean_url, safe_target_host).

    Rules:
    - HTTPS scheme ONLY (rejects http://, file://, ftp://, gopher://, etc.)
    - Standard HTTPS ports only (443 or 8443; blocks internal/DB ports)
    - Rejects embedded credentials (user:pass@host)
    - Rejects direct loopback/private/CGNAT/link-local/cloud-metadata IPs and internal hostnames
    - Resolves DNS and verifies EVERY returned A/AAAA record is a public routable IP
    """
    cleaned = (raw_url or "").strip()
    parsed = urlparse(cleaned)

    if parsed.scheme.lower() != "https":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook kustom wajib menggunakan protokol aman https://.",
        )
    if parsed.username or parsed.password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL webhook tidak boleh memuat kredensial tertanam.",
        )
    try:
        port = parsed.port
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Port URL webhook tidak valid.",
        ) from exc
    if port is not None and port not in _ALLOWED_HTTPS_PORTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Port webhook tidak diizinkan; gunakan HTTPS standar (443).",
        )
    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname or hostname in _BLOCKED_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Host webhook diblokir oleh kebijakan keamanan Anti-SSRF.",
        )

    # Reject raw IP literals that are non-public
    try:
        ipaddress.ip_address(hostname)
        if _is_forbidden_ip(hostname):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Alamat IP lokal/privat/metadata diblokir oleh kebijakan Anti-SSRF.",
            )
    except ValueError:
        # Not an IP literal; resolve DNS records
        if resolve_dns:
            try:
                addr_info = socket.getaddrinfo(hostname, parsed.port or 443, type=socket.SOCK_STREAM)
            except socket.gaierror as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Domain webhook tidak dapat di-resolve melalui DNS.",
                ) from exc

            resolved_ips = {info[4][0] for info in addr_info if info and info[4]}
            if not resolved_ips:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Domain webhook tidak memiliki alamat IP yang valid.",
                )
            for ip_str in resolved_ips:
                if _is_forbidden_ip(ip_str):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Domain webhook mengarah ke IP internal/privat dan diblokir oleh Anti-SSRF.",
                    )

    return cleaned, hostname
