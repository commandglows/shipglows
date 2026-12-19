#!/usr/bin/env python3
"""Read-only Google Search Console CLI using only the Python standard library."""

import argparse
import json
import os
import secrets
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlparse
from urllib.request import Request, urlopen

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from shipglows_http import classify_provider_error, load_contract_bridge, secure_private_path  # noqa: E402

READONLY_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
WEBMASTERS_URL = "https://www.googleapis.com/webmasters/v3"
INSPECTION_URL = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"


class GscError(RuntimeError):
    pass


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "shipglows" / "gsc"


def token_path(profile: str) -> Path:
    if not profile.replace("-", "").replace("_", "").isalnum():
        raise GscError("Invalid profile name. Use letters, numbers, '-' or '_'.")
    return config_dir() / f"{profile}.json"


def write_private_json(path: Path, value: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    secure_private_path(path.parent, is_dir=True)
    temp = path.with_suffix(".tmp")
    with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as handle:
        json.dump(value, handle)
        handle.write("\n")
    os.replace(temp, path)
    secure_private_path(path, is_dir=False)


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise GscError("No authorized profile. Run: shipglows-gsc auth login --client-secrets <file>") from error
    except json.JSONDecodeError as error:
        raise GscError("Stored GSC credentials are invalid. Run auth logout, then auth login again.") from error


def load_client(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))["installed"]
        if not value["client_id"] or not value.get("client_secret"):
            raise KeyError("client_id")
        return value
    except (FileNotFoundError, KeyError, TypeError, json.JSONDecodeError) as error:
        raise GscError("Expected a Google OAuth Desktop client-secret JSON containing an 'installed' object.") from error


def request_json(url: str, method="GET", data=None, token=None, opener=urlopen) -> dict:
    headers = {"Accept": "application/json"}
    payload = None
    if data is not None:
        payload = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, data=payload, headers=headers, method=method)
    try:
        with opener(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        body = error.read().decode("utf-8", "replace")
        try:
            detail = json.loads(body).get("error", {}).get("message", "Google API request failed")
        except json.JSONDecodeError:
            detail = "Google API request failed"
        raise GscError(f"Google API error ({error.code}): {detail}") from error
    except (URLError, TimeoutError) as error:
        raise GscError("Google API request failed: network unavailable or timed out.") from error


def refresh_token(profile: str, opener=urlopen) -> str:
    credentials = read_json(token_path(profile))
    if not credentials.get("refresh_token"):
        raise GscError("Profile has no refresh token. Run auth login again.")
    form = urlencode({"client_id": credentials["client_id"], "client_secret": credentials["client_secret"], "refresh_token": credentials["refresh_token"], "grant_type": "refresh_token"}).encode()
    request = Request(TOKEN_URL, data=form, headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        with opener(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))["access_token"]
    except (HTTPError, KeyError, json.JSONDecodeError, URLError) as error:
        raise GscError("Authorization expired or was revoked. Run auth login again.") from error


def require_date(value: str) -> str:
    if len(value) != 10 or value[4] != "-" or value[7] != "-" or not value.replace("-", "").isdigit():
        raise argparse.ArgumentTypeError("date must use YYYY-MM-DD")
    return value


def api_url(path: str) -> str:
    return f"{WEBMASTERS_URL}/sites/{quote(path, safe='') }"


def command_sites(args):
    return request_json(f"{WEBMASTERS_URL}/sites", token=refresh_token(args.profile))


def command_sitemaps(args):
    return request_json(f"{api_url(args.site)}/sitemaps", token=refresh_token(args.profile))


def command_performance(args):
    dimensions = args.dimension or ["page"]
    allowed = {"date", "query", "page", "country", "device", "searchAppearance"}
    if any(value not in allowed for value in dimensions):
        raise GscError("Unsupported dimension. Use date, query, page, country, device, or searchAppearance.")
    body = {"startDate": args.start_date, "endDate": args.end_date, "dimensions": dimensions, "type": args.search_type, "rowLimit": args.row_limit}
    if args.scope:
        if args.scope != "generativeAi":
            raise GscError("Unsupported scope. Use generativeAi.")
        if args.search_type not in {"web", "discover"}:
            raise GscError("Generative AI scope supports web and discover search types.")
        if "query" in dimensions:
            raise GscError("Generative AI scope does not support query dimensions.")
        body["scope"] = args.scope
    return request_json(f"{api_url(args.site)}/searchAnalytics/query", method="POST", data=body, token=refresh_token(args.profile))


def _rows_total(rows: list[dict], key: str) -> float:
    return sum(float(row.get(key, 0) or 0) for row in rows)


def _monthly_report(args):
    from datetime import date

    start = date.fromisoformat(args.start_date)
    end = date.fromisoformat(args.end_date)
    if end < start:
        raise GscError("end-date must be on or after start-date.")
    import calendar
    full_month = start.day == 1 and start.year == end.year and start.month == end.month and end.day == calendar.monthrange(end.year, end.month)[1]
    if args.search_type not in {"web", "discover"}:
        raise GscError("Generative AI reporting supports web and discover search types.")
    base = {"profile": args.profile, "site": args.site, "start_date": args.start_date, "end_date": args.end_date, "search_type": args.search_type, "row_limit": args.row_limit}
    web = command_performance(type("Args", (), {**base, "dimension": ["page"] , "scope": None})())
    ai = command_performance(type("Args", (), {**base, "dimension": ["page"], "scope": "generativeAi"})())
    web_rows, ai_rows = web.get("rows", []), ai.get("rows", [])
    web_clicks, ai_clicks = _rows_total(web_rows, "clicks"), _rows_total(ai_rows, "clicks")
    web_impressions = _rows_total(web_rows, "impressions")
    ai_pages = []
    for row in ai_rows:
        page = (row.get("keys") or [None])[0]
        impressions, clicks = float(row.get("impressions", 0) or 0), float(row.get("clicks", 0) or 0)
        ai_pages.append({"page": page, "impressions": int(impressions), "clicks": int(clicks), "ctr": row.get("ctr")})
    low_ctr = [page for page in ai_pages if page["impressions"] >= args.high_impressions and (page["clicks"] / page["impressions"] if page["impressions"] else 0) < args.low_ctr]
    ai_history_start = date(2026, 5, 18)
    historical_coverage_complete = start >= ai_history_start
    notes = []
    if not historical_coverage_complete:
        notes.append("Generative AI history begins on 2026-05-18; this period is only partially covered by Google's AI data.")
    if not ai_rows:
        notes.append("Google reports no AI rows when the period has no generative AI impressions; this is missing data, not proof of zero site performance.")
    return {
        "property": args.site,
        "period": {"start_date": args.start_date, "end_date": args.end_date, "complete_calendar_month": full_month, "generative_ai_history_complete": historical_coverage_complete},
        "search_type": args.search_type,
        "google_web": {"clicks": int(web_clicks), "impressions": int(web_impressions), "data_available": bool(web_rows)},
        "generative_ai": {"clicks": int(ai_clicks), "impressions": int(_rows_total(ai_rows, "impressions")), "ctr": (ai_clicks / _rows_total(ai_rows, "impressions")) if _rows_total(ai_rows, "impressions") else None, "click_share_of_web_clicks": (ai_clicks / web_clicks) if web_clicks else None, "data_available": bool(ai_rows), "pages": ai_pages, "high_impressions_low_clicks": low_ctr},
        "notes": notes,
    }


def command_report_monthly(args):
    return _monthly_report(args)


def command_inspect(args):
    if urlparse(args.url).scheme not in {"https", "http"}:
        raise GscError("URL inspection requires an absolute http(s) URL.")
    return request_json(INSPECTION_URL, method="POST", data={"inspectionUrl": args.url, "siteUrl": args.site}, token=refresh_token(args.profile))


def command_status(args):
    path = token_path(args.profile)
    return {"profile": args.profile, "authorized": path.exists(), "token_path": str(path) if path.exists() else None, "scope": READONLY_SCOPE}


def command_logout(args):
    path = token_path(args.profile)
    if path.exists():
        path.unlink()
    return {"profile": args.profile, "authorized": False}


def command_login(args):
    client = load_client(Path(args.client_secrets))
    state = secrets.token_urlsafe(24)
    server = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    server.socket.settimeout(180)
    redirect_uri = f"http://127.0.0.1:{server.server_port}/callback"
    query = urlencode({"client_id": client["client_id"], "redirect_uri": redirect_uri, "response_type": "code", "scope": READONLY_SCOPE, "access_type": "offline", "prompt": "consent", "state": state})
    webbrowser.open(f"{AUTH_URL}?{query}")
    server.timeout = 180
    try:
        request = server.get_request()[0]
    except OSError as error:
        server.server_close()
        raise GscError("OAuth callback timed out or could not be received; no credentials were saved.") from error
    raw = request.recv(8192).decode("utf-8", "replace")
    request.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n\r\nShipGlows authorization received. You may close this tab.")
    request.close(); server.server_close()
    values = parse_qs(urlparse(raw.split(" ")[1]).query)
    if values.get("state", [""])[0] != state or not values.get("code"):
        raise GscError("OAuth callback was invalid or cancelled; no credentials were saved.")
    form = urlencode({"code": values["code"][0], "client_id": client["client_id"], "client_secret": client["client_secret"], "redirect_uri": redirect_uri, "grant_type": "authorization_code"}).encode()
    response = request_json(TOKEN_URL, method="POST", data=None, opener=lambda req, timeout: urlopen(Request(TOKEN_URL, data=form, headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST"), timeout=timeout))
    if not response.get("refresh_token"):
        raise GscError("Google did not return a refresh token. Retry auth login and approve consent.")
    write_private_json(token_path(args.profile), {"client_id": client["client_id"], "client_secret": client["client_secret"], "refresh_token": response["refresh_token"], "created_at": int(time.time()), "scope": READONLY_SCOPE})
    return {"profile": args.profile, "authorized": True, "scope": READONLY_SCOPE}


def parser():
    root = argparse.ArgumentParser(prog="shipglows-gsc", description="Read-only Google Search Console API CLI")
    root.add_argument("--profile", default="default")
    commands = root.add_subparsers(dest="command", required=True)
    auth = commands.add_parser("auth").add_subparsers(dest="auth_command", required=True)
    login = auth.add_parser("login"); login.add_argument("--client-secrets", required=True); login.set_defaults(handler=command_login)
    auth.add_parser("status").set_defaults(handler=command_status)
    auth.add_parser("logout").set_defaults(handler=command_logout)
    commands.add_parser("sites").set_defaults(handler=command_sites)
    sitemap = commands.add_parser("sitemaps"); sitemap.add_argument("--site", required=True); sitemap.set_defaults(handler=command_sitemaps)
    perf = commands.add_parser("performance"); perf.add_argument("--site", required=True); perf.add_argument("--start-date", required=True, type=require_date); perf.add_argument("--end-date", required=True, type=require_date); perf.add_argument("--dimension", action="append"); perf.add_argument("--search-type", default="web", choices=["web", "image", "video", "news", "discover", "googleNews"]); perf.add_argument("--scope", choices=["generativeAi"]); perf.add_argument("--row-limit", default=1000, type=int); perf.set_defaults(handler=command_performance)
    report = commands.add_parser("report-monthly", help="Compare Google web and generative AI clicks by page for a period"); report.add_argument("--site", required=True); report.add_argument("--start-date", required=True, type=require_date); report.add_argument("--end-date", required=True, type=require_date); report.add_argument("--search-type", default="web", choices=["web", "discover"]); report.add_argument("--row-limit", default=1000, type=int); report.add_argument("--high-impressions", default=100, type=int); report.add_argument("--low-ctr", default=0.01, type=float); report.set_defaults(handler=command_report_monthly)
    inspect = commands.add_parser("inspect"); inspect.add_argument("--site", required=True); inspect.add_argument("--url", required=True); inspect.set_defaults(handler=command_inspect)
    return root


def _resolve_gsc_command(argv: list[str]) -> str:
    skip_next = False
    for token in argv:
        if skip_next:
            skip_next = False
            continue
        if token == "--profile":
            skip_next = True
            continue
        if token.startswith("--profile="):
            continue
        if not token.startswith("-"):
            return f"web.gsc_{token}"
    return "web.gsc"


def _legacy_main(argv=None):
    args = parser().parse_args(argv)
    try:
        print(json.dumps(args.handler(args), indent=2, sort_keys=True))
        return 0
    except GscError as error:
        print(f"shipglows-gsc: {error}", file=sys.stderr)
        return 2


def main(argv=None):
    bridge = load_contract_bridge()
    if bridge is not None:
        wrapped = bridge(
            "web.gsc",
            _legacy_main,
            list(sys.argv[1:] if argv is None else argv),
            command_resolver=_resolve_gsc_command,
            error_classifier=classify_provider_error,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
