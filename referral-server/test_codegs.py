#!/usr/bin/env python3
"""Runs Code.gs inside QuickJS with mocked Apps Script services and exercises the API.

Requires: pip install quickjs  --  run: python3 test_codegs.py
"""
import json
import sys
import quickjs

MOCKS = r"""
var __props = {};
var PropertiesService = {
  getScriptProperties: function () {
    return {
      getProperty: function (k) { return Object.prototype.hasOwnProperty.call(__props, k) ? __props[k] : null; },
      setProperty: function (k, v) { __props[k] = String(v); }
    };
  }
};
var LockService = {
  getScriptLock: function () {
    return { tryLock: function () { return true; }, releaseLock: function () {} };
  }
};
var __uuidCounter = 0;
var Utilities = {
  getUuid: function () {
    __uuidCounter++;
    var s = '';
    for (var i = 0; i < 32; i++) {
      s += '0123456789abcdef'.charAt(Math.floor(Math.random() * 16));
    }
    return s.substr(0, 8) + '-' + s.substr(8, 4) + '-' + s.substr(12, 4) + '-' + s.substr(16, 4) + '-' + s.substr(20, 12);
  }
};
var ContentService = {
  MimeType: { JSON: 'application/json' },
  createTextOutput: function (s) {
    return { text: s, mime: null, setMimeType: function (m) { this.mime = m; return this; } };
  }
};
var HtmlService = {
  XFrameOptionsMode: { DEFAULT: 'DEFAULT', ALLOWALL: 'ALLOWALL' },
  createHtmlOutputFromFile: function (name) {
    return {
      fileName: name,
      title: null,
      meta: {},
      setTitle: function (t) { this.title = t; return this; },
      addMetaTag: function (n, c) { this.meta[n] = c; return this; },
      setXFrameOptionsMode: function (m) { this.xframe = m; return this; }
    };
  }
};
function __call(method, params, body) {
  var e = { parameter: params || {} };
  if (body !== undefined) e.postData = { contents: JSON.stringify(body) };
  var out = method === 'POST' ? doPost(e) : doGet(e);
  return JSON.parse(out.text);
}
function __reset() { __props = {}; }
"""

TESTS = r"""
var results = [];
function check(name, cond) { results.push({ name: name, ok: !!cond }); }

__reset();
var alice = 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa';
var bob = 'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb';
var carol = 'cccccccccccccccccccccccccccccccc';

// health + empty status
var h = __call('GET', { action: 'health' });
check('health', h.ok === true && h.service === 'study-timer-referral');
var st0 = __call('GET', { action: 'status', deviceId: alice });
check('status before issue: no code', st0.ok === true && st0.code === null && st0.claimStatus === 'none');

// issue idempotent
var a1 = __call('POST', { action: 'issue' }, { deviceId: alice });
check('issue ok', a1.ok === true && typeof a1.code === 'string' && a1.code.length === 7);
check('issue alphabet', /^[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{7}$/.test(a1.code));
var a2 = __call('POST', { action: 'issue' }, { deviceId: alice });
check('issue idempotent', a2.code === a1.code);
var acode = a1.code;

// invalid device
var bad = __call('POST', { action: 'issue' }, { deviceId: 'abc' });
check('invalid device rejected', bad.ok === false && bad.error === 'invalid_device');
var bad2 = __call('POST', { action: 'claim' }, { deviceId: bob, code: 'AB' });
check('short code rejected', bad2.ok === false && bad2.error === 'invalid_code');

// self referral
var selfc = __call('POST', { action: 'claim' }, { deviceId: alice, code: acode });
check('self referral blocked', selfc.ok === false && selfc.error === 'self_referral');

// unknown code
var nf = __call('POST', { action: 'claim' }, { deviceId: bob, code: 'ZZZZZZZ' });
check('unknown code', nf.ok === false && nf.error === 'not_found');

// bob claims alice code (lowercase + spaces)
var cl = __call('POST', { action: 'claim' }, { deviceId: bob, code: ' ' + acode.toLowerCase() + ' ' });
check('claim pending', cl.ok === true && cl.claimStatus === 'pending' && cl.claimedCode === acode && cl.status === 'pending' && cl.bannerOffUntil === 0);
var aliceSt = __call('GET', { action: 'status', deviceId: alice });
check('alice invited=1 pending=1', aliceSt.invitedCount === 1 && aliceSt.pendingCount === 1 && aliceSt.rewardedCount === 0 && aliceSt.bannerOffUntil === 0);

// duplicate claim blocked
var dup = __call('POST', { action: 'claim' }, { deviceId: bob, code: acode });
check('already claimed', dup.ok === false && dup.error === 'already_claimed');

// complete rewards both sides
var t0 = Date.now();
var comp = __call('POST', { action: 'complete' }, { deviceId: bob });
check('complete rewarded', comp.ok === true && comp.rewarded === true && comp.alreadyCompleted === false && comp.claimStatus === 'completed');
check('claimer +72h', comp.bannerOffUntil >= t0 + 72 * 3600 * 1000 - 50 && comp.bannerOffUntil <= Date.now() + 72 * 3600 * 1000 + 50);
var aliceSt2 = __call('GET', { action: 'status', deviceId: alice });
check('referrer rewarded once', aliceSt2.rewardedCount === 1 && aliceSt2.pendingCount === 0 && aliceSt2.invitedCount === 1);
check('both until equal', aliceSt2.bannerOffUntil === comp.bannerOffUntil);

// repeat complete is idempotent
var comp2 = __call('POST', { action: 'complete' }, { deviceId: bob });
check('complete idempotent', comp2.rewarded === true && comp2.alreadyCompleted === true && comp2.bannerOffUntil === comp.bannerOffUntil);
var aliceSt3 = __call('GET', { action: 'status', deviceId: alice });
check('no double reward', aliceSt3.bannerOffUntil === aliceSt2.bannerOffUntil && aliceSt3.rewardedCount === 1);

// carol claims + completes -> alice stacks another 72h
var cc = __call('POST', { action: 'issue' }, { deviceId: carol });
check('carol issue', cc.ok === true && cc.code !== acode);
var cl2 = __call('POST', { action: 'claim' }, { deviceId: carol, code: acode });
check('carol claim ok', cl2.ok === true && cl2.claimStatus === 'pending');
var comp3 = __call('POST', { action: 'complete' }, { deviceId: carol });
check('carol complete', comp3.rewarded === true);
var aliceSt4 = __call('GET', { action: 'status', deviceId: alice });
check('referrer stacks 72h', aliceSt4.bannerOffUntil === aliceSt2.bannerOffUntil + 72 * 3600 * 1000);
check('referrer rewardedCount=2', aliceSt4.rewardedCount === 2 && aliceSt4.invitedCount === 2);

// complete with no claim is noop
var nobody = 'dddddddddddddddddddddddddddddddd';
var noop = __call('POST', { action: 'complete' }, { deviceId: nobody });
check('no claim noop', noop.ok === true && noop.rewarded === false && noop.claimStatus === 'none');

// bad json
var e = { parameter: { action: 'issue' }, postData: { contents: '{oops' } };
var badJson = JSON.parse(doPost(e).text);
check('bad json', badJson.ok === false && badJson.error === 'invalid_json');

// unknown action
var unk = __call('GET', { action: 'zzz' });
check('unknown action', unk.ok === false && unk.error === 'not_found');

// plain GET gives hint
var hint = __call('GET', {});
check('plain get hint', hint.ok === true && hint.service === 'study-timer-referral');

// privacy policy page (?page=privacy)
var pv = doGet({ parameter: { page: 'privacy' } });
check('privacy page html output', pv && typeof pv === 'object' && pv.fileName === 'privacy' && typeof pv.setTitle === 'function' && typeof pv.addMetaTag === 'function');
check('privacy page title', pv.title === '개인정보 처리방침 | 공부 타이머 · Study Timer');
check('privacy page viewport meta', pv.meta['viewport'] === 'width=device-width, initial-scale=1');
var pvUp = doGet({ parameter: { page: 'PRIVACY' } });
check('privacy page case-insensitive', pvUp && pvUp.fileName === 'privacy');
var pvAction = doGet({ parameter: { page: 'privacy', action: 'health' } });
check('privacy page wins over action', pvAction && pvAction.fileName === 'privacy');
var pvPost = doPost({ parameter: { page: 'privacy' } });
check('privacy page GET only', JSON.parse(pvPost.text).ok === false && JSON.parse(pvPost.text).error === 'not_found');
var pvOther = __call('GET', { page: 'about' });
check('unknown page falls back to json hint', pvOther.ok === true && pvOther.service === 'study-timer-referral');

// property keys all under st05_ prefix and per-record size small
var keys = Object.keys(__props);
check('keys prefixed', keys.length > 0 && keys.every(function (k) { return k.indexOf('st05_') === 0; }));
var maxLen = 0;
keys.forEach(function (k) { if (__props[k].length > maxLen) maxLen = __props[k].length; });
check('property size under 9KB (' + maxLen + ')', maxLen < 8192);

JSON.stringify(results);
"""

ctx = quickjs.Context()
ctx.eval(MOCKS)
ctx.eval(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'Code.gs'), encoding='utf-8').read())
raw = ctx.eval(TESTS)
results = json.loads(raw)

# privacy.html: the file HtmlService serves for ?page=privacy
privacy_path = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'privacy.html')
privacy_html = open(privacy_path, encoding='utf-8').read()
results.append({'name': 'privacy.html has ko/en policy', 'ok': '개인정보 처리방침' in privacy_html and 'Privacy Policy — Study Timer' in privacy_html and 'dh6442@gmail.com' in privacy_html})
results.append({'name': 'privacy.html has no scriptlets', 'ok': '<?' not in privacy_html and '?>' not in privacy_html})
results.append({'name': 'privacy.html has viewport meta', 'ok': 'name="viewport"' in privacy_html})

failed = [r for r in results if not r['ok']]
for r in results:
    print(('PASS ' if r['ok'] else 'FAIL ') + r['name'])
print('\n%d PASS / %d FAIL' % (len(results) - len(failed), len(failed)))
sys.exit(1 if failed else 0)
