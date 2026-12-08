"""Conservative, shared identifier normalization. No network requests."""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

DOI_PATTERN = re.compile(r"10\.\d{4,9}/[^\s]+", re.IGNORECASE)
TRACKING_KEYS = {"fbclid", "gclid", "dclid", "msclkid", "mc_cid", "mc_eid"}


def normalize_doi(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    doi = value.strip()
    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", doi, flags=re.IGNORECASE)
    doi = re.sub(r"^doi:\s*", "", doi, flags=re.IGNORECASE)
    if not DOI_PATTERN.fullmatch(doi) or any(ord(c) < 32 or ord(c) == 127 for c in doi):
        raise ValueError("DOI must have the form 10.1234/suffix (or a doi.org URL)")
    return doi.lower()


def normalize_url(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    raw = value.strip()
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in raw) or "\\" in raw:
        raise ValueError("URL cannot contain whitespace, control characters, or backslashes")
    try:
        parts = urlsplit(raw)
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            raise ValueError("URL must be an absolute HTTP or HTTPS URL")
        if parts.username is not None or parts.password is not None:
            raise ValueError("URLs containing credentials are not supported")
        host = parts.hostname.lower().encode("idna").decode("ascii")
        if ":" in host:  # IPv6
            host = f"[{host}]"
        elif not re.fullmatch(r"[a-z0-9.-]+", host) or host.startswith(".") or ".." in host:
            raise ValueError("URL hostname is invalid")
        port = parts.port
        if port is not None and port < 1:
            raise ValueError("URL port must be between 1 and 65535")
        scheme = parts.scheme.lower()
        if port is not None and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
            host = f"{host}:{port}"
        query = [
            (key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
            if not key.lower().startswith("utm_") and key.lower() not in TRACKING_KEYS
        ]
        # Preserve query order and repeated keys; some servers give their order meaning.
        path = parts.path.rstrip("/")
        return urlunsplit((scheme, host, path, urlencode(query), ""))
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"Invalid URL: {exc}") from exc
