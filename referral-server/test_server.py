#!/usr/bin/env python3
"""Tests for the Study Timer referral server (python3 -m unittest test_server -v)."""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

import server as ref

HOUR_MS = 60 * 60 * 1000


class FakeClock:
    def __init__(self, start=1_800_000_000_000):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, ms):
        self.now += ms


def device(tag):
    return ("%032x" % (abs(hash(tag)) & ((1 << 128) - 1)))[:32]


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_file = os.path.join(self.tmp.name, "data.json")
        self.store = ref.ReferralStore(self.data_file)
        self.clock = FakeClock()
        self.svc = ref.ReferralService(self.store, now_ms=self.clock)
        self.alice = "a" * 32
        self.bob = "b" * 32
        self.carol = "c" * 32

    def tearDown(self):
        self.tmp.cleanup()

    def test_issue_is_idempotent_and_code_format(self):
        first = self.svc.issue(self.alice)
        self.assertTrue(first["ok"])
        self.assertEqual(len(first["code"]), ref.CODE_LEN)
        self.assertTrue(all(ch in ref.CODE_ALPHABET for ch in first["code"]))
        second = self.svc.issue(self.alice)
        self.assertEqual(first["code"], second["code"])
        self.assertEqual(second["invitedCount"], 0)
        self.assertEqual(second["rewardedCount"], 0)
        self.assertEqual(second["bannerOffUntil"], 0)
        self.assertEqual(second["claimStatus"], "none")

    def test_invalid_device_rejected(self):
        for bad in ["", "abc", "bad space " * 4, "x" * 100, "가나다라마바사아"]:
            with self.assertRaises(ref.ReferralError) as ctx:
                self.svc.issue(bad)
            self.assertEqual(ctx.exception.code, "invalid_device")

    def test_full_referral_flow_rewards_both_sides_once(self):
        alice_code = self.svc.issue(self.alice)["code"]
        claimed = self.svc.claim(self.bob, alice_code.lower())
        self.assertEqual(claimed["status"], "pending")
        self.assertEqual(claimed["claimStatus"], "pending")
        self.assertEqual(claimed["claimedCode"], alice_code)
        self.assertEqual(claimed["bannerOffUntil"], 0)

        alice_status = self.svc.status(self.alice)
        self.assertEqual(alice_status["invitedCount"], 1)
        self.assertEqual(alice_status["pendingCount"], 1)
        self.assertEqual(alice_status["rewardedCount"], 0)
        self.assertEqual(alice_status["bannerOffUntil"], 0)

        now = self.clock.now
        done = self.svc.complete(self.bob)
        self.assertTrue(done["rewarded"])
        self.assertFalse(done["alreadyCompleted"])
        self.assertEqual(done["claimStatus"], "completed")
        self.assertEqual(done["bannerOffUntil"], now + 72 * HOUR_MS)

        alice_status = self.svc.status(self.alice)
        self.assertEqual(alice_status["invitedCount"], 1)
        self.assertEqual(alice_status["pendingCount"], 0)
        self.assertEqual(alice_status["rewardedCount"], 1)
        self.assertEqual(alice_status["bannerOffUntil"], now + 72 * HOUR_MS)

        # Completing again (e.g. app retry) must not stack another 72h.
        self.clock.advance(5 * HOUR_MS)
        again = self.svc.complete(self.bob)
        self.assertTrue(again["rewarded"])
        self.assertTrue(again["alreadyCompleted"])
        self.assertEqual(again["bannerOffUntil"], now + 72 * HOUR_MS)
        self.assertEqual(self.svc.status(self.alice)["bannerOffUntil"], now + 72 * HOUR_MS)

    def test_self_referral_blocked(self):
        alice_code = self.svc.issue(self.alice)["code"]
        with self.assertRaises(ref.ReferralError) as ctx:
            self.svc.claim(self.alice, alice_code)
        self.assertEqual(ctx.exception.code, "self_referral")
        self.assertEqual(ctx.exception.http_status, 400)

    def test_unknown_and_malformed_codes(self):
        self.svc.issue(self.alice)
        with self.assertRaises(ref.ReferralError) as ctx:
            self.svc.claim(self.bob, "ZZZZZZZ")
        self.assertEqual(ctx.exception.code, "not_found")
        for bad in ["AB", "ABCDEFGHI", "", None, "!!!"]:
            with self.assertRaises(ref.ReferralError) as ctx:
                self.svc.claim(self.bob, bad)
            self.assertEqual(ctx.exception.code, "invalid_code")

    def test_one_claim_per_device(self):
        alice_code = self.svc.issue(self.alice)["code"]
        carol_code = self.svc.issue(self.carol)["code"]
        self.svc.claim(self.bob, alice_code)
        with self.assertRaises(ref.ReferralError) as ctx:
            self.svc.claim(self.bob, carol_code)
        self.assertEqual(ctx.exception.code, "already_claimed")
        self.assertEqual(ctx.exception.http_status, 409)

    def test_complete_without_claim_is_noop(self):
        self.svc.issue(self.alice)
        res = self.svc.complete(self.alice)
        self.assertFalse(res["rewarded"])
        self.assertEqual(res["claimStatus"], "none")
        self.assertEqual(res["bannerOffUntil"], 0)

    def test_rewards_stack_for_referrer(self):
        alice_code = self.svc.issue(self.alice)["code"]
        self.svc.claim(self.bob, alice_code)
        self.svc.complete(self.bob)
        self.clock.advance(10 * HOUR_MS)
        self.svc.claim(self.carol, alice_code)
        self.clock.advance(2 * HOUR_MS)
        before = self.svc.status(self.alice)["bannerOffUntil"]
        self.svc.complete(self.carol)
        after = self.svc.status(self.alice)["bannerOffUntil"]
        self.assertEqual(after, before + 72 * HOUR_MS)
        self.assertEqual(self.svc.status(self.alice)["rewardedCount"], 2)
        self.assertEqual(self.svc.status(self.alice)["invitedCount"], 2)

    def test_data_survives_reload(self):
        alice_code = self.svc.issue(self.alice)["code"]
        self.svc.claim(self.bob, alice_code)
        self.svc.complete(self.bob)
        reloaded = ref.ReferralService(ref.ReferralStore(self.data_file), now_ms=self.clock)
        self.assertEqual(reloaded.status(self.alice)["code"], alice_code)
        self.assertEqual(reloaded.status(self.alice)["rewardedCount"], 1)
        self.assertEqual(reloaded.status(self.bob)["claimStatus"], "completed")


class HttpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.httpd = ref.create_server("127.0.0.1", 0, os.path.join(self.tmp.name, "d.json"))
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def _call(self, method, path, body=None):
        url = "http://127.0.0.1:%d%s" % (self.port, path)
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_rest_endpoints(self):
        alice = "1" * 32
        bob = "2" * 32
        st, issued = self._call("POST", "/referral/issue", {"deviceId": alice})
        self.assertEqual(st, 200)
        self.assertTrue(issued["ok"])
        code = issued["code"]

        st, claimed = self._call("POST", "/referral/claim", {"deviceId": bob, "code": code})
        self.assertEqual(st, 200)
        self.assertEqual(claimed["claimStatus"], "pending")

        st, status = self._call("GET", "/referral/status?deviceId=" + alice)
        self.assertEqual(st, 200)
        self.assertEqual(status["invitedCount"], 1)
        self.assertEqual(status["pendingCount"], 1)

        st, done = self._call("POST", "/referral/complete", {"deviceId": bob})
        self.assertEqual(st, 200)
        self.assertTrue(done["rewarded"])
        self.assertGreater(done["bannerOffUntil"], 0)

        st, status = self._call("GET", "/referral/status?deviceId=" + alice)
        self.assertEqual(status["rewardedCount"], 1)
        self.assertEqual(status["bannerOffUntil"], done["bannerOffUntil"])

        st, err = self._call("POST", "/referral/claim", {"deviceId": bob, "code": code})
        self.assertEqual(st, 409)
        self.assertEqual(err["error"], "already_claimed")

    def test_action_query_aliases_for_apps_script(self):
        alice = "3" * 32
        bob = "4" * 32
        st, issued = self._call("POST", "/?action=issue", {"deviceId": alice})
        self.assertEqual(st, 200)
        code = issued["code"]
        st, claimed = self._call("POST", "/?action=claim", {"deviceId": bob, "code": code})
        self.assertEqual(st, 200)
        self.assertEqual(claimed["claimStatus"], "pending")
        st, done = self._call("POST", "/?action=complete", {"deviceId": bob})
        self.assertTrue(done["rewarded"])
        st, status = self._call("GET", "/?action=status&deviceId=" + alice)
        self.assertEqual(status["rewardedCount"], 1)

    def test_unknown_route_and_bad_json(self):
        st, body = self._call("GET", "/nope")
        self.assertEqual(st, 404)
        self.assertFalse(body["ok"])
        url = "http://127.0.0.1:%d/referral/issue" % self.port
        req = urllib.request.Request(url, data=b"{not json", method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("expected 400")
        except urllib.error.HTTPError as err:
            self.assertEqual(err.code, 400)
            body = json.loads(err.read().decode("utf-8"))
            self.assertEqual(body["error"], "invalid_json")


if __name__ == "__main__":
    unittest.main()
