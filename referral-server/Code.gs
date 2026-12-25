/**
 * Study Timer v0.5 — Referral server for Google Apps Script (free, no billing, no card).
 *
 * Deploy once (see README_KO.md for the click-by-click guide):
 *   1. script.google.com → New project → paste this whole file into Code.gs → Save
 *   2. Deploy → New deployment → type: Web app
 *        - Execute as: Me (dh6442@gmail.com)
 *        - Who has access: Anyone
 *   3. Copy the Web app URL (ends with /exec) into
 *        study-timer/gradle.properties → referralServerUrl=<that URL>
 *      and rebuild the APK (GitHub Actions workflow_dispatch).
 *
 * API (the Android app calls these as <exec-url>?action=...):
 *   POST ?action=issue     {"deviceId":"..."}
 *   POST ?action=claim     {"deviceId":"...","code":"ABC2345"}
 *   POST ?action=complete  {"deviceId":"..."}
 *   GET  ?action=status&deviceId=...
 *   GET  ?action=health
 *   GET  ?page=privacy   → public privacy policy HTML page (Play Store listing)
 *
 * Data: one Script Property per user/code/claim under the "st05_" prefix
 * (deviceId is a SHA-256 hash made on the phone — no names, emails or ads IDs).
 * Anyone who has the /exec URL can call it; anti-abuse is limited to per-device
 * one-claim, self-referral blocking and one-time completion. That is the trade-off
 * of a keyless free backend; see README_KO.md.
 */

var REWARD_MS = 72 * 60 * 60 * 1000; // 72 hours of banner-free reward
var CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; // no 0/O/1/I look-alikes (32 chars)
var CODE_LEN = 7;
var MIN_CODE_LEN = 6;
var MAX_CODE_LEN = 8;
var PREFIX = 'st05_';
var SERVICE_NAME = 'study-timer-referral';

function doGet(e) {
  return route_('GET', e);
}

function doPost(e) {
  return route_('POST', e);
}

function route_(method, e) {
  var params = (e && e.parameter) || {};
  var action = String(params.action || '').toLowerCase();
  var page = String(params.page || '').toLowerCase();
  var body = {};

  if (method === 'GET' && page === 'privacy') {
    return privacyPage_();
  }

  if (method === 'POST') {
    try {
      var raw = (e && e.postData && e.postData.contents) ? e.postData.contents : '';
      body = raw ? JSON.parse(raw) : {};
    } catch (err) {
      return json_({ ok: false, error: 'invalid_json', message: 'Request body is not valid JSON.' });
    }
    if (!body || typeof body !== 'object') body = {};
  }

  try {
    if (action === 'health') {
      return json_({ ok: true, service: SERVICE_NAME, time: Date.now() });
    }
    if (action === 'issue') {
      return json_(apiIssue_(String(body.deviceId || '')));
    }
    if (action === 'claim') {
      return json_(apiClaim_(String(body.deviceId || ''), body.code));
    }
    if (action === 'complete') {
      return json_(apiComplete_(String(body.deviceId || '')));
    }
    if (action === 'status') {
      return json_(apiStatus_(String(params.deviceId || '')));
    }
    if (!action && method === 'GET') {
      return json_({ ok: true, service: SERVICE_NAME, hint: 'Use ?action=issue|claim|complete|status' });
    }
    return json_({ ok: false, error: 'not_found', message: 'Unknown action.' });
  } catch (err) {
    if (err && err.referral) {
      return json_({ ok: false, error: err.code, message: err.message });
    }
    return json_({ ok: false, error: 'server_error', message: 'Internal server error.' });
  }
}

// ------------------------------------------------------------------ storage

function props_() {
  return PropertiesService.getScriptProperties();
}

function readJson_(key) {
  var raw = props_().getProperty(key);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch (err) {
    return null;
  }
}

function writeJson_(key, obj) {
  props_().setProperty(key, JSON.stringify(obj));
}

function getUser_(deviceId) {
  return readJson_(PREFIX + 'u_' + deviceId);
}

function saveUser_(deviceId, user) {
  writeJson_(PREFIX + 'u_' + deviceId, user);
}

function getClaim_(deviceId) {
  return readJson_(PREFIX + 'l_' + deviceId);
}

function saveClaim_(deviceId, claim) {
  writeJson_(PREFIX + 'l_' + deviceId, claim);
}

function codeOwner_(code) {
  var owner = props_().getProperty(PREFIX + 'c_' + code);
  return owner ? owner : null;
}

function saveCode_(code, deviceId) {
  props_().setProperty(PREFIX + 'c_' + code, deviceId);
}

function withLock_(fn) {
  var lock = LockService.getScriptLock();
  var got = false;
  try {
    got = lock.tryLock(10000);
  } catch (err) {
    got = false;
  }
  try {
    return fn();
  } finally {
    if (got) {
      try {
        lock.releaseLock();
      } catch (ignore) {
      }
    }
  }
}

// ------------------------------------------------------------------ helpers

function referralErr_(code, message) {
  return { referral: true, code: code, message: message };
}

function json_(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function privacyPage_() {
  return HtmlService.createHtmlOutputFromFile('privacy')
    .setTitle('개인정보 처리방침 | 공부 타이머 · Study Timer')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

function isValidDevice_(deviceId) {
  if (typeof deviceId !== 'string') return false;
  if (deviceId.length < 8 || deviceId.length > 64) return false;
  for (var i = 0; i < deviceId.length; i++) {
    var ch = deviceId.charAt(i);
    var ok = (ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') || ch === '_' || ch === '-';
    if (!ok) return false;
  }
  return true;
}

function normalizeCode_(code) {
  if (code === null || code === undefined) return '';
  var s = String(code).toUpperCase();
  var out = '';
  for (var i = 0; i < s.length; i++) {
    var ch = s.charAt(i);
    if ((ch >= '0' && ch <= '9') || (ch >= 'A' && ch <= 'Z')) out += ch;
  }
  return out;
}

function newCode_() {
  for (var attempt = 0; attempt < 64; attempt++) {
    var uuid = Utilities.getUuid().replace(/-/g, '');
    var code = '';
    for (var i = 0; i < CODE_LEN; i++) {
      var byteVal = parseInt(uuid.substr(i * 2, 2), 16) & 255;
      code += CODE_ALPHABET.charAt(byteVal % CODE_ALPHABET.length);
    }
    if (!codeOwner_(code)) return code;
  }
  throw referralErr_('server_busy', 'Could not generate a referral code.');
}

function newUser_(now) {
  return {
    code: null,
    bannerOffUntil: 0,
    invitedCount: 0,
    rewardedCount: 0,
    createdAt: now,
    updatedAt: now
  };
}

function statusPayload_(deviceId, now) {
  var user = getUser_(deviceId) || {};
  var claim = getClaim_(deviceId);
  var invited = Number(user.invitedCount || 0);
  var rewarded = Number(user.rewardedCount || 0);
  return {
    ok: true,
    deviceId: deviceId,
    code: user.code ? user.code : null,
    invitedCount: invited,
    rewardedCount: rewarded,
    pendingCount: Math.max(0, invited - rewarded),
    bannerOffUntil: Number(user.bannerOffUntil || 0),
    claimStatus: claim && claim.status ? claim.status : 'none',
    claimedCode: claim && claim.code ? claim.code : null,
    serverTime: now
  };
}

// ------------------------------------------------------------------ API

function apiIssue_(deviceId) {
  if (!isValidDevice_(deviceId)) {
    throw referralErr_('invalid_device', 'Invalid device id.');
  }
  return withLock_(function () {
    var now = Date.now();
    var user = getUser_(deviceId);
    if (!user) {
      user = newUser_(now);
      saveUser_(deviceId, user);
    }
    if (!user.code) {
      var code = newCode_();
      saveCode_(code, deviceId);
      user.code = code;
      user.updatedAt = now;
      saveUser_(deviceId, user);
    }
    return statusPayload_(deviceId, now);
  });
}

function apiClaim_(deviceId, rawCode) {
  if (!isValidDevice_(deviceId)) {
    throw referralErr_('invalid_device', 'Invalid device id.');
  }
  var code = normalizeCode_(rawCode);
  if (code.length < MIN_CODE_LEN || code.length > MAX_CODE_LEN) {
    throw referralErr_('invalid_code', 'Referral code must be 6-8 letters/digits.');
  }
  return withLock_(function () {
    var now = Date.now();
    if (getClaim_(deviceId)) {
      throw referralErr_('already_claimed', 'This device already entered a referral code.');
    }
    var owner = codeOwner_(code);
    if (!owner) {
      throw referralErr_('not_found', 'Referral code not found.');
    }
    if (owner === deviceId) {
      throw referralErr_('self_referral', 'You cannot use your own referral code.');
    }
    var referrer = getUser_(owner);
    if (!referrer) {
      referrer = newUser_(now);
      referrer.code = code;
    }
    var claimer = getUser_(deviceId);
    if (!claimer) {
      claimer = newUser_(now);
    }
    referrer.invitedCount = Number(referrer.invitedCount || 0) + 1;
    referrer.updatedAt = now;
    claimer.updatedAt = now;
    saveUser_(owner, referrer);
    saveUser_(deviceId, claimer);
    saveClaim_(deviceId, {
      code: code,
      referrer: owner,
      status: 'pending',
      createdAt: now,
      completedAt: null
    });
    var payload = statusPayload_(deviceId, now);
    payload.status = 'pending';
    payload.claimedCode = code;
    return payload;
  });
}

function apiComplete_(deviceId) {
  if (!isValidDevice_(deviceId)) {
    throw referralErr_('invalid_device', 'Invalid device id.');
  }
  return withLock_(function () {
    var now = Date.now();
    var claim = getClaim_(deviceId);
    var user = getUser_(deviceId);
    if (!user) {
      user = newUser_(now);
      saveUser_(deviceId, user);
    }
    if (!claim) {
      var none = statusPayload_(deviceId, now);
      none.rewarded = false;
      none.alreadyCompleted = false;
      return none;
    }
    if (claim.status === 'completed') {
      var already = statusPayload_(deviceId, now);
      already.rewarded = true;
      already.alreadyCompleted = true;
      return already;
    }

    var referrerId = claim.referrer;
    var referrer = getUser_(referrerId);
    if (!referrer) {
      referrer = newUser_(now);
    }
    var claimerUntil = Math.max(now, Number(user.bannerOffUntil || 0)) + REWARD_MS;
    var referrerUntil = Math.max(now, Number(referrer.bannerOffUntil || 0)) + REWARD_MS;
    user.bannerOffUntil = claimerUntil;
    user.updatedAt = now;
    referrer.bannerOffUntil = referrerUntil;
    referrer.rewardedCount = Number(referrer.rewardedCount || 0) + 1;
    referrer.updatedAt = now;
    claim.status = 'completed';
    claim.completedAt = now;

    saveUser_(deviceId, user);
    saveUser_(referrerId, referrer);
    saveClaim_(deviceId, claim);

    var payload = statusPayload_(deviceId, now);
    payload.rewarded = true;
    payload.alreadyCompleted = false;
    payload.referrerRewarded = true;
    return payload;
  });
}

function apiStatus_(deviceId) {
  if (!isValidDevice_(deviceId)) {
    throw referralErr_('invalid_device', 'Invalid device id.');
  }
  return statusPayload_(deviceId, Date.now());
}
