#!/usr/bin/env python3
"""Read-only Google Search Console CLI using only the Python standard library."""

import argparse
import calendar
from datetime import date, timedelta
import json
import os
import re
import secrets
import stat
import sys
import tempfile
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, urlopen, build_opener

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

try:
    from cli.contract.path_confinement import WINDOWS_RESERVED_DEVICE_NAMES, is_reparse_or_symlink
except ImportError:
    WINDOWS_RESERVED_DEVICE_NAMES = frozenset({
        "con", "prn", "aux", "nul", "conin$", "conout$",
        *(f"com{i}" for i in range(0, 10)),
        *(f"lpt{i}" for i in range(0, 10)),
    })

    def is_reparse_or_symlink(path: Path) -> bool:
        try:
            if path.is_symlink():
                return True
            if hasattr(path, "is_junction") and path.is_junction():
                return True
            if os.name == "nt":
                st = os.lstat(path)
                return bool(getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
        except OSError:
            return False
        return False

from shipglows_http import classify_provider_error, load_contract_bridge, safe_message, secure_private_path  # noqa: E402

READONLY_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
WEBMASTERS_URL = "https://www.googleapis.com/webmasters/v3"
INSPECTION_URL = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
MAX_GSC_RESPONSE_BYTES = 16 * 1024 * 1024
_PROFILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_GSC_OPENER = build_opener(_NoRedirectHandler())


class GscError(RuntimeError):
    pass


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "shipglows" / "gsc"


def token_path(profile: str) -> Path:
    if not _PROFILE_RE.fullmatch(profile) or profile.lower() in WINDOWS_RESERVED_DEVICE_NAMES:
        raise GscError("Invalid profile name. Use letters, numbers, '-' or '_'.")
    return config_dir() / f"{profile}.json"


def write_private_json(path: Path, value: dict) -> None:
    if is_reparse_or_symlink(path.parent):
        raise GscError("Refusing to write credentials under a symlink or junction directory.")
    if is_reparse_or_symlink(path):
        raise GscError("Refusing to overwrite a symlink or junction credential file.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    secure_private_path(path.parent, is_dir=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temp = Path(temp_name)
    handed_off = False
    try:
        if os.name != "nt":
            os.chmod(temp, 0o600)
        handed_off = True
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        secure_private_path(temp, is_dir=False)
        if is_reparse_or_symlink(path):
            raise GscError("Refusing to overwrite a symlink or junction credential file.")
        os.replace(temp, path)
        secure_private_path(path, is_dir=False)
    finally:
        if not handed_off:
            os.close(fd)
        if temp.exists():
            temp.unlink(missing_ok=True)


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


def request_json(url: str, method="GET", data=None, token=None, opener=None) -> dict:
    headers = {"Accept": "application/json"}
    payload = None
    if data is not None:
        payload = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, data=payload, headers=headers, method=method)
    active_opener = opener or _GSC_OPENER.open
    try:
        with active_opener(request, timeout=30) as response:
            raw = response.read(MAX_GSC_RESPONSE_BYTES + 1)
            if len(raw) > MAX_GSC_RESPONSE_BYTES:
                raise GscError("Google API response exceeded the safety size limit.")
            return json.loads(raw.decode("utf-8"))
    except HTTPError as error:
        try:
            body = error.read(MAX_GSC_RESPONSE_BYTES).decode("utf-8", "replace")
        finally:
            error.close()
        try:
            detail = json.loads(body).get("error", {}).get("message", "Google API request failed")
        except json.JSONDecodeError:
            detail = "Google API request failed"
        detail = safe_message(detail, token or "")
        raise GscError(f"Google API error ({error.code}): {detail}") from error
    except (URLError, TimeoutError) as error:
        raise GscError("Google API request failed: network unavailable or timed out.") from error


def refresh_token(profile: str, opener=None) -> str:
    credentials = read_json(token_path(profile))
    if not credentials.get("refresh_token"):
        raise GscError("Profile has no refresh token. Run auth login again.")
    form = urlencode({"client_id": credentials["client_id"], "client_secret": credentials["client_secret"], "refresh_token": credentials["refresh_token"], "grant_type": "refresh_token"}).encode()
    request = Request(TOKEN_URL, data=form, headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    active_opener = opener or _GSC_OPENER.open
    try:
        with active_opener(request, timeout=30) as response:
            raw = response.read(MAX_GSC_RESPONSE_BYTES + 1)
            if len(raw) > MAX_GSC_RESPONSE_BYTES:
                raise GscError("Google OAuth response exceeded the safety size limit.")
            return json.loads(raw.decode("utf-8"))["access_token"]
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


def command_sitemaps_audit(args):
    token = refresh_token(args.profile)
    if args.site:
        targets = [{"siteUrl": site_url, "permissionLevel": None} for site_url in args.site]
    else:
        entries = request_json(f"{WEBMASTERS_URL}/sites", token=token).get("siteEntry") or []
        targets = sorted(entries, key=lambda item: item.get("siteUrl", ""))
    results = []
    for target in targets:
        site_url = target["siteUrl"]
        permission_level = target.get("permissionLevel")
        try:
            payload = request_json(f"{api_url(site_url)}/sitemaps", token=token)
        except GscError as err:
            results.append(
                {
                    "siteUrl": site_url,
                    "permissionLevel": permission_level,
                    "status": "error",
                    "error": str(err),
                    "sitemapCount": 0,
                    "errors": 0,
                    "warnings": 0,
                    "sitemaps": [],
                }
            )
            continue
        sitemaps = payload.get("sitemap") or []
        total_errors = sum(int(item.get("errors") or 0) for item in sitemaps)
        total_warnings = sum(int(item.get("warnings") or 0) for item in sitemaps)
        if not sitemaps:
            status = "missing"
        elif total_errors > 0:
            status = "error"
        elif all(bool(item.get("isPending")) and not item.get("lastDownloaded") for item in sitemaps):
            status = "pending"
        else:
            status = "ok"
        results.append(
            {
                "siteUrl": site_url,
                "permissionLevel": permission_level,
                "status": status,
                "sitemapCount": len(sitemaps),
                "errors": total_errors,
                "warnings": total_warnings,
                "sitemaps": [
                    {
                        "path": item.get("path"),
                        "isPending": bool(item.get("isPending")),
                        "lastSubmitted": item.get("lastSubmitted"),
                        "lastDownloaded": item.get("lastDownloaded"),
                        "errors": int(item.get("errors") or 0),
                        "warnings": int(item.get("warnings") or 0),
                    }
                    for item in sitemaps
                ],
            }
        )
    return {
        "profile": args.profile,
        "summary": {
            "total_sites": len(results),
            "ok": sum(1 for item in results if item["status"] == "ok"),
            "pending": sum(1 for item in results if item["status"] == "pending"),
            "missing": sum(1 for item in results if item["status"] == "missing"),
            "error": sum(1 for item in results if item["status"] == "error"),
        },
        "missing_sites": [item["siteUrl"] for item in results if item["status"] == "missing"],
        "error_sites": [item["siteUrl"] for item in results if item["status"] == "error"],
        "sites": results,
    }


def command_performance(args):
    dimensions = args.dimension or ["page"]
    allowed = {"date", "query", "page", "country", "device", "searchAppearance"}
    if any(value not in allowed for value in dimensions):
        raise GscError("Unsupported dimension. Use date, query, page, country, device, or searchAppearance.")
    body = {"startDate": args.start_date, "endDate": args.end_date, "dimensions": dimensions, "type": args.search_type, "rowLimit": args.row_limit}
    if args.scope:
        if args.scope != "generativeAi":
            raise GscError("Unsupported scope. Use generativeAi.")
        if args.search_type not in {"web", "webMultimodal", "discover"}:
            raise GscError("Generative AI scope supports web, webMultimodal and discover search types.")
        if {"query", "searchAppearance"}.intersection(dimensions):
            raise GscError("Generative AI scope does not support query or searchAppearance dimensions.")
        body["scope"] = args.scope
    return request_json(f"{api_url(args.site)}/searchAnalytics/query", method="POST", data=body, token=refresh_token(args.profile))


AI_HISTORY_START = date(2026, 5, 18)


def _totals(rows):
    return {key: sum(int(row[key]) for row in rows) if rows else None
            for key in ("clicks", "impressions")}


def command_ctr_alerts(args):
    if not 1 <= args.row_limit <= 25000:
        raise GscError("Invalid row limit.")

    def fetch(start, end, dimension):
        query = argparse.Namespace(
            site=args.site, profile=args.profile, search_type="web", scope=None,
            start_date=start.isoformat(), end_date=end.isoformat(),
            dimension=[dimension], row_limit=28 if dimension == "date" else args.row_limit,
        )
        return command_performance(query).get("rows", [])

    if args.end_date:
        try:
            end = date.fromisoformat(args.end_date)
        except ValueError as exc:
            raise GscError("Use a valid calendar end date.") from exc
    else:
        # Search Analytics defaults to final data. Avoid comparing a partial week.
        today = date.today()
        days = fetch(today - timedelta(days=27), today, "date")
        if not days:
            raise GscError("No recent Search Console date available for comparison.")
        end = date.fromisoformat(max(row["keys"][0] for row in days))

    def period(last):
        first = last - timedelta(days=27)
        rows = fetch(first, last, "page")
        pages = {}
        for row in rows:
            if any(row.get(k) is None for k in ("clicks", "impressions", "position")):
                continue
            if row["impressions"] <= 0:
                continue
            pages[row["keys"][0]] = {
                "clicks": int(row["clicks"]), "impressions": int(row["impressions"]),
                "ctr": row["clicks"] / row["impressions"], "position": row["position"],
            }
        return {"startDate": first.isoformat(), "endDate": last.isoformat()}, pages, len(rows)

    if end < date.min + timedelta(days=55):
        raise GscError("End date must allow two 28-day periods.")
    previous, before, n_before = period(end - timedelta(days=28))
    current, after, n_after = period(end)
    shared = before.keys() & after.keys()
    alerts = []
    for page in shared:
        old, new = before[page], after[page]
        if abs(new["position"] - old["position"]) > 1:
            continue
        if abs(new["impressions"] - old["impressions"]) * 10 > old["impressions"]:
            continue
        # Compare integer cross-products so an exact 20% drop stays excluded.
        if new["clicks"] * old["impressions"] * 5 >= old["clicks"] * new["impressions"] * 4:
            continue
        alerts.append({
            "page": page, "previous": old, "current": new,
            "lostClicks": old["clicks"] - new["clicks"],
            "ctrChangePct": (new["ctr"] / old["ctr"] - 1) * 100,
        })
    alerts.sort(key=lambda item: (-item["lostClicks"], item["page"]))
    return {
        "site": args.site, "previous": previous, "current": current,
        "comparedPages": len(shared), "truncated": max(n_before, n_after) >= args.row_limit,
        "alerts": alerts,
    }


def command_report_monthly(args):
    try:
        start, end = date.fromisoformat(args.start_date), date.fromisoformat(args.end_date)
    except ValueError as exc:
        raise GscError("Use valid calendar dates.") from exc
    if end < start or (end - start).days >= 25000:
        raise GscError("Invalid date range for daily totals.")
    if not 1 <= args.row_limit <= 25000 or args.high_impressions < 1 or not 0 <= args.low_ctr <= 1:
        raise GscError("Invalid row limit, impression threshold or CTR.")
    first_ai = max(start, AI_HISTORY_START)

    def fetch(dimension, ai=False):
        if ai and first_ai > end:
            return []
        query = argparse.Namespace(
            site=args.site, profile=args.profile, search_type="web", end_date=args.end_date,
            start_date=first_ai.isoformat() if ai else args.start_date,
            dimension=[dimension], scope="generativeAi" if ai else None,
            row_limit=args.row_limit if dimension == "page" else 25000,
        )
        return command_performance(query).get("rows", [])

    # Daily property totals are independent of page aggregation and top-row limits.
    web, ai = fetch("date"), fetch("date", True)
    pages = [{"page": row["keys"][0], "clicks": int(row["clicks"]),
              "impressions": int(row["impressions"]), "ctr": row["ctr"]}
             for row in fetch("page", True)]
    months = []
    cursor = start
    while cursor <= end:
        last = cursor.replace(day=calendar.monthrange(cursor.year, cursor.month)[1])
        until = min(last, end)
        key = cursor.strftime("%Y-%m")
        total = _totals([r for r in web if r["keys"][0].startswith(key)])
        generated = _totals([r for r in ai if r["keys"][0].startswith(key)])
        ratio = None
        if cursor >= AI_HISTORY_START and total["clicks"] and generated["clicks"] is not None:
            ratio = generated["clicks"] / total["clicks"]
        months.append({
            "month": key, "start_date": cursor.isoformat(), "end_date": until.isoformat(),
            "complete_calendar_month": cursor.day == 1 and until == last and last < date.today(),
            "generative_ai_history_complete": cursor >= AI_HISTORY_START,
            "google_web": total, "generative_ai": generated,
            "click_share_of_web_clicks": ratio,
        })
        if until == end:
            break
        cursor = until + timedelta(days=1)
    return {
        "property": args.site, "search_type": "web", "months": months,
        "pages": pages, "page_limit_reached": len(pages) == args.row_limit,
        "high_impressions_low_clicks": [
            page for page in pages
            if page["impressions"] >= args.high_impressions and page["ctr"] < args.low_ctr
        ],
    }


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
    request = None
    try:
        server.socket.settimeout(180)
        redirect_uri = f"http://127.0.0.1:{server.server_port}/callback"
        query = urlencode({"client_id": client["client_id"], "redirect_uri": redirect_uri, "response_type": "code", "scope": READONLY_SCOPE, "access_type": "offline", "prompt": "consent", "state": state})
        webbrowser.open(f"{AUTH_URL}?{query}")
        server.timeout = 180
        try:
            request = server.get_request()[0]
        except OSError as error:
            raise GscError("OAuth callback timed out or could not be received; no credentials were saved.") from error
        raw = request.recv(8192).decode("utf-8", "replace")
        request.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nCache-Control: no-store\r\n\r\nShipGlows authorization received. You may close this tab.")
    finally:
        if request is not None:
            request.close()
        server.server_close()
    request_line = raw.splitlines()[0] if raw else ""
    parts = request_line.split(" ")
    if len(parts) < 2:
        raise GscError("OAuth callback was invalid or cancelled; no credentials were saved.")
    parsed_cb = urlparse(parts[1])
    if parsed_cb.path != "/callback":
        raise GscError("OAuth callback was invalid or cancelled; no credentials were saved.")
    values = parse_qs(parsed_cb.query)
    if not secrets.compare_digest(values.get("state", [""])[0], state) or not values.get("code"):
        raise GscError("OAuth callback was invalid or cancelled; no credentials were saved.")
    form = urlencode({"code": values["code"][0], "client_id": client["client_id"], "client_secret": client["client_secret"], "redirect_uri": redirect_uri, "grant_type": "authorization_code"}).encode()
    response = request_json(
        TOKEN_URL,
        method="POST",
        data=None,
        opener=lambda req, timeout: _GSC_OPENER.open(
            Request(TOKEN_URL, data=form, headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST"),
            timeout=timeout,
        ),
    )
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
    sitemaps_audit = commands.add_parser("sitemaps-audit", help="Audit sitemap registration across accessible GSC properties"); sitemaps_audit.add_argument("--site", action="append"); sitemaps_audit.set_defaults(handler=command_sitemaps_audit)
    perf = commands.add_parser("performance"); perf.add_argument("--site", required=True); perf.add_argument("--start-date", required=True, type=require_date); perf.add_argument("--end-date", required=True, type=require_date); perf.add_argument("--dimension", action="append"); perf.add_argument("--search-type", default="web", choices=["web", "webMultimodal", "image", "video", "news", "discover", "googleNews"]); perf.add_argument("--scope", choices=["generativeAi"]); perf.add_argument("--row-limit", default=1000, type=int); perf.set_defaults(handler=command_performance)
    alerts = commands.add_parser("ctr-alerts", help="Find CTR losses over two consecutive 28-day periods")
    alerts.add_argument("--site", required=True)
    alerts.add_argument("--end-date", type=require_date)
    alerts.add_argument("--row-limit", default=25000, type=int)
    alerts.set_defaults(handler=command_ctr_alerts)
    report = commands.add_parser("report-monthly", help="Compare Google web and generative AI clicks by page for a period"); report.add_argument("--site", required=True); report.add_argument("--start-date", required=True, type=require_date); report.add_argument("--end-date", required=True, type=require_date); report.add_argument("--search-type", default="web", choices=["web"]); report.add_argument("--row-limit", default=1000, type=int); report.add_argument("--high-impressions", default=100, type=int); report.add_argument("--low-ctr", default=0.01, type=float); report.set_defaults(handler=command_report_monthly)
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
            return f"web.gsc_{token.replace('-', '_')}"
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
