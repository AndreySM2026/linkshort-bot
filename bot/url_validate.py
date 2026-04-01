import re
from urllib.parse import urlparse

import validators

MAX_URL_LEN = 2048
_ALLOWED = re.compile(r"^https?://", re.I)


def is_valid_shorten_url(url: str) -> bool:
    if not url or len(url) > MAX_URL_LEN:
        return False
    if not _ALLOWED.match(url.strip()):
        return False
    u = url.strip()
    if not validators.url(u):
        return False
    parsed = urlparse(u)
    if not parsed.netloc or "." not in parsed.netloc:
        return False
    return True
