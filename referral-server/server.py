#!/usr/bin/env python3
"""
Study Timer v0.5 — lightweight referral server (reference implementation).

Zero dependencies (Python 3.8+ standard library). Stores data in a JSON file.

Endpoints (REST style):
    POST /referral/issue     {"deviceId": "..."}
    POST /referral/claim     {"deviceId": "...", "code": "ABC2345"}
    POST /referral/complete  {"deviceId": "..."}
    GET  /referral/status?deviceId=...

Apps Script compatible aliases (used when the app talks to a .../exec URL):
    POST /?action=issue|claim|complete   (JSON body)
    GET  /?action=status&deviceId=...
    GET  /health

Run locally:
    python3 server.py                        # listens on 0.0.0.0:8787
    PORT=9000 REFERRAL_DATA_FILE=/tmp/r.json python3 server.py
"""

import json
import os
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

REWARD_MS = 72 * 60 * 60 * 1000  # 72 hours of banner-free reward
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I look-alikes (32 chars)
CODE_LEN = 7
MAX_CODE_LEN = 8
MIN_CODE_LEN = 6


def _is_valid_device(device_id):
    if not isinstance(device_id, str):
        return False
    if len(device_id) < 8 or len(device_id) > 64:
        return False
    for ch in device_id:
        if not (ch.isdigit() or ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch in "_-"):
            return False
    return True


def normalize_code(code):
    if not isinstance(code, str):
        return ""
    return "".join(ch for ch in code.upper() if ch.isalnum())


class ReferralError(Exception):
    def __init__(self, code, message, http_status=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class ReferralStore:
    """File-backed JSON store. All mutations happen under a lock."""

    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        self.data = {"version": 1, "users": {}, "codes": {}, "claims": {}}
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                self.data["users"] = loaded.get("users") or {}
                self.data["codes"] = loaded.get("codes") or {}
                self.data["claims"] = loaded.get("claims") or {}
        except FileNotFoundError:
            pass
        except (ValueError, OSError):
            # Keep the corrupt file for inspection instead of silently overwriting it.
            try:
                os.replace(self.path, self.path + ".corrupt")
            except OSError:
                pass

    def _save(self):
        folder = os.path.dirname(os.path.abspath(self.path))
        if folder and not os.path.isdir(folder):
            os.makedirs(folder, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, self.path)


class ReferralService:
    def __init__(self, store, now_ms=None):
        self.store = store
        self._now = now_ms or (lambda: int(time.time() * 1000))

    # ---------------------------------------------------------------- helpers

    def _user(self, device_id, create=False, now=0):
        users = self.store.data["users"]
        user = users.get(device_id)
        if user is None and create:
            user = {
                "code": None,
                "bannerOffUntil": 0,
                "invitedCount": 0,
                "rewardedCount": 0,
                "createdAt": now,
                "updatedAt": now,
            }
            users[device_id] = user
        return user

    def _new_code(self):
        codes = self.store.data["codes"]
        for _ in range(64):
            raw = secrets.token_bytes(CODE_LEN)
            code = "".join(CODE_ALPHABET[b % len(CODE_ALPHABET)] for b in raw)
            if code not in codes:
                return code
        raise ReferralError("server_busy", "Could not generate a referral code.", 503)

    def _status_payload(self, device_id, now):
        user = self._user(device_id) or {}
        claim = self.store.data["claims"].get(device_id)
        claim_status = claim.get("status") if claim else "none"
        invited = int(user.get("invitedCount") or 0)
        rewarded = int(user.get("rewardedCount") or 0)
        return {
            "ok": True,
            "deviceId": device_id,
            "code": user.get("code"),
            "invitedCount": invited,
            "rewardedCount": rewarded,
            "pendingCount": max(0, invited - rewarded),
            "bannerOffUntil": int(user.get("bannerOffUntil") or 0),
            "claimStatus": claim_status or "none",
            "claimedCode": claim.get("code") if claim else None,
            "serverTime": now,
        }

    # ---------------------------------------------------------------- API

    def issue(self, device_id):
        with self.store.lock:
            if not _is_valid_device(device_id):
                raise ReferralError("invalid_device", "Invalid device id.")
            now = self._now()
            user = self._user(device_id, create=True, now=now)
            if not user.get("code"):
                code = self._new_code()
                self.store.data["codes"][code] = device_id
                user["code"] = code
                user["updatedAt"] = now
                self.store._save()
            return self._status_payload(device_id, now)

    def claim(self, device_id, code):
        with self.store.lock:
            if not _is_valid_device(device_id):
                raise ReferralError("invalid_device", "Invalid device id.")
            norm = normalize_code(code)
            if len(norm) < MIN_CODE_LEN or len(norm) > MAX_CODE_LEN:
                raise ReferralError("invalid_code", "Referral code must be 6-8 letters/digits.")
            now = self._now()
            claims = self.store.data["claims"]
            existing = claims.get(device_id)
            if existing:
                raise ReferralError("already_claimed", "This device already entered a referral code.", 409)
            owner = self.store.data["codes"].get(norm)
            if not owner:
                raise ReferralError("not_found", "Referral code not found.", 404)
            if owner == device_id:
                raise ReferralError("self_referral", "You cannot use your own referral code.")
            referrer = self._user(owner, create=True, now=now)
            claimer = self._user(device_id, create=True, now=now)
            referrer["invitedCount"] = int(referrer.get("invitedCount") or 0) + 1
            referrer["updatedAt"] = now
            claimer["updatedAt"] = now
            claims[device_id] = {
                "code": norm,
                "referrer": owner,
                "status": "pending",
                "createdAt": now,
                "completedAt": None,
            }
            self.store._save()
            payload = self._status_payload(device_id, now)
            payload["status"] = "pending"
            payload["claimedCode"] = norm
            return payload

    def complete(self, device_id):
        with self.store.lock:
            if not _is_valid_device(device_id):
                raise ReferralError("invalid_device", "Invalid device id.")
            now = self._now()
            claims = self.store.data["claims"]
            claim = claims.get(device_id)
            user = self._user(device_id, create=True, now=now)
            if not claim:
                payload = self._status_payload(device_id, now)
                payload["rewarded"] = False
                payload["alreadyCompleted"] = False
                return payload
            if claim.get("status") == "completed":
                payload = self._status_payload(device_id, now)
                payload["rewarded"] = True
                payload["alreadyCompleted"] = True
                return payload

            referrer_id = claim.get("referrer")
            referrer = self._user(referrer_id, create=True, now=now)
            claimer_until = max(now, int(user.get("bannerOffUntil") or 0)) + REWARD_MS
            referrer_until = max(now, int(referrer.get("bannerOffUntil") or 0)) + REWARD_MS
            user["bannerOffUntil"] = claimer_until
            user["updatedAt"] = now
            referrer["bannerOffUntil"] = referrer_until
            referrer["rewardedCount"] = int(referrer.get("rewardedCount") or 0) + 1
            referrer["updatedAt"] = now
            claim["status"] = "completed"
            claim["completedAt"] = now
            self.store._save()
            payload = self._status_payload(device_id, now)
            payload["rewarded"] = True
            payload["alreadyCompleted"] = False
            payload["referrerRewarded"] = True
            return payload

    def status(self, device_id):
        with self.store.lock:
            if not _is_valid_device(device_id):
                raise ReferralError("invalid_device", "Invalid device id.")
            return self._status_payload(device_id, self._now())


# -------------------------------------------------------------------- HTTP

SERVICE_NAME = "study-timer-referral"


def make_handler(service):
    class Handler(BaseHTTPRequestHandler):
        server_version = "StudyTimerReferral/1.0"

        def log_message(self, fmt, *args):  # quieter default logging
            sys.stderr.write("[referral] %s - %s\n" % (self.address_string(), fmt % args))

        def _send_json(self, obj, http_status=200):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(http_status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0:
                return {}
            if length > 16384:
                raise ReferralError("payload_too_large", "Request body too large.", 413)
            raw = self.rfile.read(length)
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                raise ReferralError("invalid_json", "Request body is not valid JSON.")
            if not isinstance(parsed, dict):
                raise ReferralError("invalid_json", "Request body must be a JSON object.")
            return parsed

        def do_OPTIONS(self):
            self._send_json({"ok": True}, 200)

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def _dispatch(self, method):
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            query = parse_qs(parsed.query)
            action = (query.get("action", [""])[0] or "").strip().lower()

            if path == "/health" and method == "GET":
                self._send_json({"ok": True, "service": SERVICE_NAME, "time": service._now()})
                return

            route = None
            if path.startswith("/referral/"):
                route = path[len("/referral/"):].lower()
            elif path == "/" and action:
                route = action

            try:
                if route in ("issue", "claim", "complete"):
                    if method != "POST":
                        self._send_json({"ok": False, "error": "method_not_allowed",
                                         "message": "Use POST."}, 405)
                        return
                    body = self._read_json()
                    device_id = str(body.get("deviceId") or "")
                    if route == "issue":
                        result = service.issue(device_id)
                    elif route == "claim":
                        result = service.claim(device_id, body.get("code"))
                    else:
                        result = service.complete(device_id)
                    self._send_json(result, 200)
                elif route == "status":
                    if method != "GET":
                        self._send_json({"ok": False, "error": "method_not_allowed",
                                         "message": "Use GET."}, 405)
                        return
                    device_id = query.get("deviceId", [""])[0]
                    result = service.status(device_id)
                    self._send_json(result, 200)
                else:
                    self._send_json({"ok": False, "error": "not_found",
                                     "message": "Unknown endpoint."}, 404)
            except ReferralError as err:
                self._send_json({"ok": False, "error": err.code, "message": err.message},
                                err.http_status)
            except Exception as exc:  # pragma: no cover - defensive
                sys.stderr.write("[referral] internal error: %r\n" % (exc,))
                self._send_json({"ok": False, "error": "server_error",
                                 "message": "Internal server error."}, 500)

    return Handler


def create_server(host="0.0.0.0", port=8787, data_file=None, now_ms=None):
    data_file = data_file or os.environ.get("REFERRAL_DATA_FILE") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "data.json")
    store = ReferralStore(data_file)
    service = ReferralService(store, now_ms=now_ms)
    httpd = ThreadingHTTPServer((host, port), make_handler(service))
    httpd.service = service  # convenient for tests
    return httpd


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8787"))
    httpd = create_server(host=host, port=port)
    print("Study Timer referral server listening on http://%s:%d" % (host, port), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
