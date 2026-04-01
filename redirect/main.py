import csv
import io
import ipaddress
import os
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select

from bot.database import get_session
from bot.logging_config import configure_logging
from bot.models import Click, Link

load_dotenv()

configure_logging("redirect")

WINDOW_SEC = 60
MAX_PER_IP = 10
_ip_buckets: Dict[str, Deque[float]] = defaultdict(deque)


def _prune_ip(ip: str, now: float) -> None:
    dq = _ip_buckets[ip]
    while dq and now - dq[0] > WINDOW_SEC:
        dq.popleft()


def _rate_ok(ip: str) -> bool:
    now = time.monotonic()
    _prune_ip(ip, now)
    dq = _ip_buckets[ip]
    if len(dq) >= MAX_PER_IP:
        return False
    dq.append(now)
    return True


def _client_ip(request: Request) -> str:
    xf = request.headers.get("x-forwarded-for")
    if xf:
        return xf.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "0.0.0.0"


def _safe_inet(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    s = value.strip().split("%")[0].strip()
    if not s:
        return None
    try:
        ipaddress.ip_address(s)
    except ValueError:
        return None
    return s


app = FastAPI(title="Link redirect", docs_url=None, redoc_url=None)


@app.on_event("startup")
def _startup() -> None:
    import structlog

    structlog.get_logger().info("redirect_startup")


@app.get("/export")
def export_clicks(request: Request) -> Response:
    token = os.environ.get("EXPORT_TOKEN", "")
    got = request.headers.get("x-export-token") or ""
    if not got:
        auth = request.headers.get("authorization") or ""
        if auth.lower().startswith("bearer "):
            got = auth[7:].strip()
    if not token or got != token:
        raise HTTPException(status_code=401, detail="Unauthorized")

    output = io.StringIO()
    w = csv.writer(output)
    w.writerow(
        [
            "id",
            "link_id",
            "shortcode",
            "clicked_at",
            "ip",
            "user_agent",
            "ref_url",
        ]
    )
    with get_session() as session:
        rows = session.execute(
            select(
                Click.id,
                Click.link_id,
                Link.shortcode,
                Click.clicked_at,
                Click.ip,
                Click.user_agent,
                Click.ref_url,
            )
            .join(Link, Click.link_id == Link.id)
            .order_by(Click.id)
        ).all()
    for row in rows:
        w.writerow(
            [
                row.id,
                row.link_id,
                row.shortcode,
                row.clicked_at.isoformat() if row.clicked_at else "",
                str(row.ip) if row.ip is not None else "",
                (row.user_agent or "").replace("\n", " "),
                row.ref_url or "",
            ]
        )
    data = output.getvalue().encode("utf-8")
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="clicks.csv"'},
    )


@app.get("/{shortcode}")
def redirect_short(shortcode: str, request: Request) -> Response:
    import structlog

    log = structlog.get_logger()
    ip_raw = _client_ip(request)
    if not _rate_ok(ip_raw):
        log.warning("rate_limited", ip=ip_raw)
        raise HTTPException(status_code=429, detail="Too Many Requests")

    code = shortcode.strip().lower()[:10]
    if not code:
        raise HTTPException(status_code=404, detail="Not found")

    ua = (request.headers.get("user-agent") or "")[:2000] or None
    ref = (request.headers.get("referer") or "")[:2000] or None
    ip_pg = _safe_inet(ip_raw)

    with get_session() as session:
        link = session.scalar(select(Link).where(Link.shortcode == code))
        if not link:
            raise HTTPException(status_code=404, detail="Not found")
        session.add(
            Click(
                link_id=link.id,
                ip=ip_pg,
                user_agent=ua,
                ref_url=ref,
            )
        )
        dest = link.original_url
        lid = link.id

    log.info("redirect", shortcode=code, link_id=lid, ip=ip_raw)
    return RedirectResponse(url=dest, status_code=302)
