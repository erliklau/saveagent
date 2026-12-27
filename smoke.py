"""Bounded, read-only X API credential smoke test."""
import argparse
import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

API = "https://api.x.com/2"
MAX_BYTES = 1_000_000


class SmokeError(Exception):
    """Safe operational error; never contains credentials or response bodies."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_json(token, path, query=None):
    if not token or any(c.isspace() for c in token):
        raise SmokeError("Missing or malformed X_ACCESS_TOKEN.")
    url = API + path + ("?" + urlencode(query) if query else "")
    request = Request(url, headers={"Authorization": "Bearer " + token,
                                    "Accept": "application/json"}, method="GET")
    try:
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            body = response.read(MAX_BYTES + 1)
    except HTTPError as error:
        hints = {401: "Token expired or invalid; regenerate or authorize again.",
                 402: "Check API credits in the Developer Console.",
                 403: "Check OAuth user scopes and API access.",
                 429: "Rate limit reached; no retry attempted."}
        raise SmokeError(f"X API HTTP {error.code}. " + hints.get(error.code, "Request stopped.")) from None
    except (URLError, TimeoutError, OSError):
        raise SmokeError("X API transport failed; no retry attempted.") from None
    if len(body) > MAX_BYTES:
        raise SmokeError("Response exceeded safety limit.")
    try:
        value = json.loads(body)
    except (ValueError, UnicodeError):
        raise SmokeError("Invalid X API JSON response.") from None
    if not isinstance(value, dict) or value.get("errors"):
        raise SmokeError("X API returned an incomplete or error response.")
    return value


def check(token, mentions=False):
    result = get_json(token, "/users/me")
    user = result.get("data")
    uid = user.get("id") if isinstance(user, dict) else None
    if not isinstance(uid, str) or not re.fullmatch(r"[0-9]{1,19}", uid):
        raise SmokeError("Identity response did not include a valid user ID.")
    print("PASS: authenticated user identity verified (not printed).")
    if mentions:
        page = get_json(token, f"/users/{uid}/mentions", {"max_results": 5})
        posts = page.get("data")
        meta = page.get("meta")
        if posts is None and isinstance(meta, dict) and meta.get("result_count") == 0:
            posts = []
        if not isinstance(posts, list) or len(posts) > 5:
            raise SmokeError("Unexpected mention page response.")
        print(f"PASS: one mention page read ({len(posts)} posts; contents not printed).")
    print("PASS: no writes, refresh requests, or retries performed.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mentions", action="store_true", help="Read one bounded page of mentions.")
    args = parser.parse_args(argv)
    try:
        check(os.environ.get("X_ACCESS_TOKEN"), args.mentions)
    except SmokeError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
