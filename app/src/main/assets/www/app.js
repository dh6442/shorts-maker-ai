/* SHORTS MAKER AI v0.4
   - 데모 모드: 서버 없이 5개 언어 대본 + 장면별 B-roll 큐 + 샘플 트렌드 분석
   - 서버 모드: FastAPI 서버의 /api/trends/analyze, /api/shorts/generate 사용
   - 결과: 9:16 MP4 미리보기·다운로드, 나레이션 음성 다운로드
*/
'use strict';

var $ = function (id) { return document.getElementById(id); };
var SERVER_KEY = 'shortsServerUrl';
var PROJECTS_KEY = 'shortsProjects';
var TOPIC_NAMES = {
  auto: 'AI 트렌드 주제 제안', facts: '세계의 신기한 사실·상식', daily: '일상 속 생활 정보',
  science: '과학·기술 이야기', history: '역사·미스터리', animals: '동물·자연',
  money: '돈·경제·재테크 기초', health: '건강·생활습관'
};
var STYLE_NAMES = { informative: '정보형', story: '스토리형', list: '리스트형' };
var VOICE_NAMES = {
  soft_woman: '부드럽고 신뢰감 있는 여성', bright_woman: '밝고 생동감 있는 여성',
  calm_man: '차분하고 신뢰감 있는 남성', friendly_man: '친근하고 활기찬 남성'
};
var PROGRESS_STEPS = [
  { label: '고조회수 트렌드 분석', at: 6 },
  { label: '5개 언어 대본 작성', at: 20 },
  { label: '나레이션 음성 생성', at: 34 },
  { label: '장면별 B-roll 매칭', at: 62 },
  { label: '9:16 영상 렌더링', at: 80 },
  { label: '게시 문구·결과 정리', at: 94 }
];

/* 장면별 B-roll 키워드: 주제 테마 + 다국어 개념 사전 (서버 scenes.py와 같은 규칙) */
var VISUAL_THEMES = {
  facts: ['world map globe', 'magnifying glass research', 'old books library', 'atlas paper', 'question mark neon', 'document archive'],
  daily: ['morning routine coffee', 'kitchen home cooking', 'hands holding smartphone', 'desk workspace home', 'laundry basket home', 'city commute walking'],
  science: ['laboratory microscope', 'space nebula stars', 'dna helix science', 'circuit board macro', 'chemistry beaker', 'telescope night sky'],
  history: ['ancient ruins stone', 'old map paper', 'museum artifact', 'candle library', 'castle stone wall', 'archive documents'],
  animals: ['wild animal close up', 'forest wildlife', 'ocean underwater', 'bird flying sky', 'savanna elephant', 'insect macro green'],
  money: ['coins stack macro', 'banknote wallet', 'calculator finance', 'piggy bank savings', 'stock chart screen', 'budget notebook'],
  health: ['running outdoors morning', 'healthy food bowl', 'yoga stretching', 'glass of water', 'sleep bedroom night', 'doctor stethoscope'],
  auto: ['city timelapse night', 'person scrolling phone', 'studio light abstract', 'social media phone', 'color gradient abstract', 'camera film production']
};
var VISUAL_WORDS = [
  { en: 'thinking person portrait', ko: ['이유', '왜'], th: ['เหตุผล'], ja: ['理由'], es: ['razón'] },
  { en: 'numbers data screen', ko: ['숫자', '수치'], th: ['ตัวเลข'], ja: ['数字'], es: ['número'] },
  { en: 'checklist hands pen', ko: ['조건'], th: ['เงื่อนไข'], ja: ['条件'], es: ['condición'] },
  { en: 'open rule book', ko: ['규칙', '법칙'], th: ['กฎ'], ja: ['ルール'], es: ['regla'] },
  { en: 'scientist portrait lab', ko: ['전문가', '과학자'], th: ['ผู้เชี่ยวชาญ'], ja: ['専門家'], es: ['experto'] },
  { en: 'old archive files', ko: ['기록'], th: ['บันทึก'], ja: ['記録'], es: ['registro'] },
  { en: 'open book pages', ko: ['이야기'], th: ['เรื่อง'], ja: ['話'], es: ['historia'] },
  { en: 'magnifying glass inspection', ko: ['확인', '검토'], th: ['ตรวจสอบ'], ja: ['確認'], es: ['comprobar'] },
  { en: 'meeting decision handshake', ko: ['결론'], th: ['ข้อสรุป'], ja: ['結論'], es: ['conclusión'] },
  { en: 'hand holding smartphone save', ko: ['저장', '북마크'], th: ['บันทึกไว้'], ja: ['保存'], es: ['guardar'] },
  { en: 'coins banknotes wallet', ko: ['돈', '월급'], th: ['เงิน'], ja: ['お金'], es: ['dinero'] },
  { en: 'piggy bank savings', ko: ['저축'], th: ['ออม'], ja: ['貯金'], es: ['ahorro'] },
  { en: 'pouring water glass', ko: ['물'], th: ['น้ำ'], ja: ['水'], es: ['agua'] },
  { en: 'bedroom night sleep', ko: ['수면', '잠'], th: ['นอน'], ja: ['睡眠'], es: ['dormir'] },
  { en: 'healthy food vegetables', ko: ['건강'], th: ['สุขภาพ'], ja: ['健康'], es: ['salud'] },
  { en: 'running morning park', ko: ['운동'], th: ['ออกกำลังกาย'], ja: ['運動'], es: ['ejercicio'] },
  { en: 'cooking kitchen food', ko: ['음식', '식사'], th: ['อาหาร'], ja: ['食べ'], es: ['comida'] },
  { en: 'hands typing smartphone', ko: ['스마트폰', '휴대폰', '앱'], th: ['มือถือ'], ja: ['スマホ'], es: ['móvil'] },
  { en: 'phone battery charging', ko: ['배터리', '충전'], th: ['แบตเตอรี่'], ja: ['充電'], es: ['batería'] },
  { en: 'office desk laptop', ko: ['일', '직장'], th: ['งาน'], ja: ['仕事'], es: ['trabajo'] },
  { en: 'clock ticking macro', ko: ['시간'], th: ['เวลา'], ja: ['時間'], es: ['tiempo'] },
  { en: 'ancient ruins stone', ko: ['역사', '전쟁'], th: ['ประวัติศาสตร์'], ja: ['歴史'], es: ['historia'] },
  { en: 'old world map', ko: ['지도', '세계'], th: ['แผนที่'], ja: ['地図'], es: ['mapa'] },
  { en: 'space stars galaxy', ko: ['우주', '별'], th: ['อวกาศ'], ja: ['宇宙'], es: ['espacio'] },
  { en: 'wild animal close up', ko: ['동물'], th: ['สัตว์'], ja: ['動物'], es: ['animal'] },
  { en: 'underwater ocean', ko: ['바다', '수중'], th: ['ทะเล'], ja: ['海'], es: ['mar'] },
  { en: 'forest sunlight trees', ko: ['자연', '숲'], th: ['ธรรมชาติ'], ja: ['自然'], es: ['naturaleza'] },
  { en: 'octopus tentacles', ko: ['문어'], th: ['ปลาหมึก'], ja: ['タコ'], es: ['pulpo'] },
  { en: 'laboratory experiment', ko: ['실험'], th: ['ทดลอง'], ja: ['実験'], es: ['experimento'] },
  { en: 'technology circuit neon', ko: ['기술', '테크'], th: ['เทคโนโลยี'], ja: ['テクノロジー'], es: ['tecnología'] },
  { en: 'morning routine coffee', ko: ['습관', '아침'], th: ['นิสัย'], ja: ['習慣'], es: ['hábito'] },
  { en: 'light bulb idea', ko: ['아이디어'], th: ['ไอเดีย'], ja: ['アイデア'], es: ['idea'] },
  { en: 'scales balance comparison', ko: ['비교'], th: ['เปรียบเทียบ'], ja: ['比較'], es: ['comparar'] },
  { en: 'sunset horizon silhouette', ko: ['마지막', '끝'], th: ['สุดท้าย'], ja: ['最後'], es: ['final'] }
];
var MOTIONS = ['zoom_in', 'pan_right', 'zoom_out', 'pan_left', 'pan_up', 'diagonal'];
var MOTION_LABELS = {
  zoom_in: '줌인', zoom_out: '줌아웃', pan_right: '우측 팬', pan_left: '좌측 팬',
  pan_up: '상향 팬', diagonal: '대각 팬', video: '영상 클립'
};

var state = {
  server: '',
  online: false,
  caps: null,
  trend: null,
  current: null,
  currentLang: '',
  jobId: null,
  mode: 'demo',
  pollTimer: null
};

/* ------------------------------------------------------------------ util */
function escapeHtml(value) {
  return String(value == null ? '' : value).replace(/[&<>"']/g, function (c) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
  });
}
function toast(message) {
  var el = $('toast');
  el.textContent = message;
  el.classList.add('show');
  clearTimeout(toast.timer);
  toast.timer = setTimeout(function () { el.classList.remove('show'); }, 2600);
}
function normalizeBase(raw) {
  var value = String(raw || '').trim();
  if (!value) return '';
  if (!/^https?:\/\//i.test(value)) value = 'https://' + value;
  return value.replace(/\/+$/, '');
}
function formatWhen(value) {
  if (!value) return '';
  try {
    var d = new Date(value);
    if (isNaN(d.getTime())) return String(value);
    return d.toLocaleString('ko-KR', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  } catch (e) { return String(value); }
}
function selectedLanguages() {
  return Array.prototype.slice.call(document.querySelectorAll('.language-grid input:checked')).map(function (el) { return el.value; });
}
function currentTopicLabel() {
  var kw = $('keyword').value.trim();
  if (kw) return kw;
  return TOPIC_NAMES[$('topic').value] || '쇼츠';
}

/* ---------------------------------------------------------------- network */
function api(path, options, timeoutMs) {
  return new Promise(function (resolve, reject) {
    if (!state.server) { reject(new Error('서버 주소가 없습니다.')); return; }
    var controller = new AbortController();
    var timer = setTimeout(function () { controller.abort(); }, timeoutMs || 20000);
    var init = Object.assign({ signal: controller.signal, headers: { 'Content-Type': 'application/json' } }, options || {});
    fetch(state.server + path, init).then(function (response) {
      return response.text().then(function (text) {
        var data = null;
        try { data = text ? JSON.parse(text) : null; } catch (e) { data = null; }
        if (!response.ok) {
          var message = 'HTTP ' + response.status;
          if (data && data.detail) message = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
          var error = new Error(message);
          error.status = response.status;
          throw error;
        }
        resolve(data || {});
      });
    }).catch(function (error) {
      reject(error && error.name === 'AbortError' ? new Error('서버 응답이 느립니다(시간 초과)') : error);
    }).then(function () { clearTimeout(timer); }, function () { clearTimeout(timer); });
  });
}

function setServerChip(kind, label) {
  var chip = $('server-status');
  chip.className = 'chip ' + kind;
  chip.textContent = label;
}

function applyMode() {
  state.mode = state.online ? 'server' : 'demo';
  var notice = $('mode-notice');
  if (state.online) {
    var caps = state.caps || {};
    var live = [];
    if (caps.youtube) live.push('유튜브 실시간');
    if (caps.llm) live.push('LLM 대본');
    if (caps.tts) live.push('AI 음성');
    if (caps.ffmpeg) live.push('MP4 렌더링');
    if (caps.broll) live.push('B-roll ' + providerLabel(caps.broll));
    notice.innerHTML = '<b>서버 연결됨</b><br>' + (live.length ? live.join(' · ') + ' 사용 가능' : '서버는 연결됐지만 API 키가 비어 있어 데모 데이터로 동작합니다.');
  } else {
    notice.innerHTML = '<b>데모 모드</b><br>서버를 연결하지 않아도 대본·트렌드 분석·저장은 모두 동작합니다. 실제 AI 음성과 MP4는 서버 연결 시 생성됩니다.';
  }
}

function checkServer(options) {
  var settings = options || {};
  var raw = $('server-url').value;
  state.server = normalizeBase(raw);
  try { localStorage.setItem(SERVER_KEY, raw.trim()); } catch (e) {}
  if (!state.server) {
    state.online = false; state.caps = null;
    setServerChip('demo', '데모 모드');
    $('server-detail').textContent = '아직 연결하지 않았습니다. 데모 모드에서도 5개 언어 대본은 모두 생성됩니다.';
    applyMode();
    return Promise.resolve(false);
  }
  setServerChip('checking', '연결 확인 중');
  return api('/api/health', { method: 'GET' }, 8000).then(function (health) {
    state.online = true;
    state.caps = health.capabilities || {};
    var caps = state.caps;
    var parts = ['v' + (health.version || '?')];
    parts.push(caps.youtube ? '유튜브 실시간' : '트렌드 샘플');
    parts.push(caps.llm ? 'LLM 대본' : '기본 대본');
    parts.push(caps.tts ? 'AI 음성' : '음성 없음');
    parts.push(caps.ffmpeg ? 'MP4 렌더링' : '렌더링 없음');
    parts.push('B-roll ' + providerLabel(caps.broll) + (caps.broll_video ? ' 영상' : ' 사진'));
    setServerChip('live', '서버 연결됨');
    $('server-detail').textContent = state.server + ' · ' + parts.join(' · ');
    applyMode();
    return true;
  }).catch(function (error) {
    state.online = false; state.caps = null;
    setServerChip('offline', '연결 실패 · 데모');
    $('server-detail').textContent = '서버에 연결하지 못했습니다(' + error.message + '). 데모 모드로 계속 사용할 수 있습니다.';
    applyMode();
    if (!settings.silent) toast('서버에 연결하지 못해 데모 모드로 전환했습니다.');
    return false;
  });
}

/* ------------------------------------------------------------ demo data */
function demoTag(text) {
  var cleaned = String(text || '').replace(/[^\w가-힣\u0E00-\u0E7F\u3040-\u30FF\u4E00-\u9FFF]/g, '').slice(0, 14);
  return cleaned ? '#' + cleaned : '';
}

function buildDemoTrend() {
  var items = DEMO_TRENDS.items.map(function (item) { return Object.assign({}, item); });
  return {
    source: 'demo', is_sample: true, generated_at: new Date().toISOString(),
    items: items, insights: DEMO_TRENDS.insights.slice(), summary: DEMO_TRENDS.summary, warnings: []
  };
}

function demoScript(payload, language) {
  var phrase = payload.keyword || (DEMO_TOPICS[payload.topic] || DEMO_TOPICS.auto)[language];
  var template = DEMO_TEMPLATES[language][payload.style] || DEMO_TEMPLATES[language].informative;
  var body = template.body.slice(0, payload.duration <= 30 ? 3 : 4);
  var hook = template.hook.replace('{topic}', phrase);
  var cta = template.cta;
  var narration = [hook].concat(body, [cta]);
  var meta = DEMO_LANGS[language];
  var tags = meta.tags.slice();
  var extra = demoTag(phrase);
  if (extra && tags.indexOf(extra) === -1) tags.push(extra);
  return {
    language: language,
    language_name: meta.name,
    title: template.title.replace('{topic}', phrase),
    hook: hook, body: body, cta: cta, narration: narration,
    description: hook + '\n\n' + tags.join(' '),
    hashtags: tags.slice(0, 4),
    style: payload.style, style_label: STYLE_NAMES[payload.style] || '정보형',
    source: 'demo', estimated_seconds: Math.round(narration.join('').length / (language === 'en' || language === 'es' ? 13.5 : language === 'th' ? 11 : 5.6))
  };
}

/* --------------------------------------------------------- scene plan */
function uniqueStrings(list) {
  var out = [];
  (list || []).forEach(function (item) {
    var value = String(item == null ? '' : item).trim();
    if (value && out.indexOf(value) === -1) out.push(value);
  });
  return out;
}

function visualConcepts(text, language) {
  var lowered = String(text || '').toLowerCase();
  var found = [];
  VISUAL_WORDS.forEach(function (word) {
    var forms = word[language] || word.ko || [];
    for (var i = 0; i < forms.length; i += 1) {
      if (lowered.indexOf(String(forms[i]).toLowerCase()) !== -1) {
        found.push(word.en);
        return;
      }
    }
  });
  return found;
}

/* 데모 모드 장면 설계: 서버 scenes.py와 같은 규칙(역할별 테마 + 개념 사전). */
function demoScenePlan(script, topicKey, language) {
  var lines = (script && script.narration) || [];
  if (!lines.length) return [];
  var total = script.estimated_seconds || 30;
  var weights = lines.map(function (line) { return Math.max(8, String(line).length); });
  var sum = weights.reduce(function (a, b) { return a + b; }, 0) || 1;
  var theme = VISUAL_THEMES[topicKey] || VISUAL_THEMES.auto;
  var cursor = 0;
  var scenes = [];
  lines.forEach(function (line, index) {
    var role = index === 0 ? 'hook' : (index === lines.length - 1 ? 'cta' : 'body');
    var span = Math.max(1.8, (total * weights[index]) / sum);
    var start = cursor;
    cursor += span;
    var concepts = visualConcepts(line, language);
    var tags = [];
    if (role === 'hook') {
      tags = [theme[0]].concat(concepts.slice(0, 2), ['close up detail']);
    } else if (role === 'cta') {
      tags = ['hand holding smartphone save'].concat([theme[index % theme.length]], concepts.slice(0, 1));
    } else {
      tags = concepts.slice(0, 3);
      if (tags.length < 2) tags.push(theme[index % theme.length]);
      tags.push(theme[(index + 2) % theme.length]);
    }
    var motion = MOTIONS[scenes.length % MOTIONS.length];
    scenes.push({
      index: scenes.length, role: role, text: line,
      start: Math.round(start * 10) / 10, end: Math.round(cursor * 10) / 10,
      keywords: uniqueStrings(tags).slice(0, 4),
      motion: motion, motion_label: MOTION_LABELS[motion]
    });
  });
  return scenes;
}

function scenesFor(script, topicKey, language) {
  if (script && script.visuals && script.visuals.length) return script.visuals;
  return demoScenePlan(script, topicKey, language);
}

function formatClock(seconds) {
  var value = Math.max(0, Number(seconds) || 0);
  var minutes = Math.floor(value / 60);
  var rest = Math.round(value % 60);
  if (rest === 60) { minutes += 1; rest = 0; }
  return minutes + ':' + ('0' + rest).slice(-2);
}

function providerLabel(provider) {
  return {
    pexels: 'Pexels', pixabay: 'Pixabay', openverse: 'Openverse',
    wikimedia: 'Wikimedia', card: 'AI 생성 카드'
  }[provider] || (provider || 'B-roll');
}

function sceneRow(scene, bodyOrder) {
  var role = scene.role || 'body';
  var roleLabel = role === 'hook' ? 'HOOK' : role === 'cta' ? 'CTA' : 'BODY ' + bodyOrder;
  var cues = (scene.keywords || []).slice(0, 3).map(function (keyword) {
    return '<span class="cue-tag">' + escapeHtml(keyword) + '</span>';
  }).join('');
  var motion = scene.motion_label || MOTION_LABELS[scene.motion] || '';
  var source = scene.broll ? '<span class="cue-src">' + escapeHtml(providerLabel(scene.broll.provider)) + '</span>' : '';
  var cut = (scene.parts && scene.parts > 1)
    ? '<span class="scene-cut">컷 ' + ((scene.part || 0) + 1) + '/' + scene.parts + '</span>' : '';
  return '<div class="scene">' +
    '<div class="scene-head"><span class="scene-role ' + escapeHtml(role) + '">' + roleLabel + '</span>' +
    '<span class="scene-time">' + formatClock(scene.start) + '–' + formatClock(scene.end) + '</span>' +
    cut + (motion ? '<span class="motion">' + escapeHtml(motion) + '</span>' : '') + '</div>' +
    '<p class="scene-text">' + escapeHtml(scene.text) + '</p>' +
    '<div class="cue"><span class="cue-label">🎬 B-roll</span>' + cues + source + '</div>' +
    '</div>';
}

/* --------------------------------------------------------------- trends */
function renderTrend(trend) {
  state.trend = trend;
  $('trend-status').classList.add('hidden');
  var sample = trend.is_sample || trend.source === 'demo';
  var summary = $('trend-summary');
  summary.classList.remove('hidden');
  summary.innerHTML =
    '<div class="trend-summary-head"><span class="badge ' + (sample ? 'sample' : 'live') + '">' + (sample ? '샘플 데이터' : '유튜브 실시간') + '</span>' +
    '<span class="muted">' + escapeHtml(formatWhen(trend.generated_at)) + ' · 상위 ' + (trend.items || []).length + '개</span></div>' +
    '<p>' + escapeHtml(trend.summary || '') + '</p>' +
    (trend.warnings && trend.warnings.length ? '<p class="warn">' + escapeHtml(trend.warnings[0]) + '</p>' : '');

  $('trend-list').innerHTML = (trend.items || []).map(function (item) {
    var why = (item.why_high_views || item.why || []).slice(0, 3).map(function (reason) {
      return '<li>' + escapeHtml(reason) + '</li>';
    }).join('');
    var meta = [
      item.channel ? escapeHtml(item.channel) : '',
      item.duration_sec ? item.duration_sec + '초' : (item.duration ? item.duration + '초' : ''),
      item.hook_type || item.hook || ''
    ].filter(Boolean).map(function (text) { return '<span>' + escapeHtml(text) + '</span>'; }).join('');
    var views = item.views_label || (item.views ? Number(item.views).toLocaleString('ko-KR') : '');
    return '<article class="trend-card">' +
      '<div class="trend-top"><span class="rank">' + (item.rank || '') + '</span><h3>' + escapeHtml(item.title) + '</h3></div>' +
      '<div class="trend-meta">' + meta + '<span class="views">조회 ' + escapeHtml(views) + '</span></div>' +
      '<div class="why"><b>왜 조회수가 높았나</b><ul>' + why + '</ul></div>' +
      '<div class="trend-actions">' +
      (item.url ? '<button class="text-link" data-open-url="' + escapeHtml(item.url) + '">영상 보기</button>' : '') +
      '<button class="text-link" data-angle="' + escapeHtml(item.title) + '">이 주제로 제작</button>' +
      '</div></article>';
  }).join('');

  var insights = (trend.insights || []).map(function (insight) {
    return '<li><b>' + escapeHtml(insight.title) + '</b><span>' + escapeHtml(insight.detail) + '</span></li>';
  }).join('');
  $('trend-insights').innerHTML = insights ? '<div class="insight-box"><b>이번 표본의 공통점</b><ul>' + insights + '</ul></div>' : '';

  bindDynamicActions();
}

function runTrend(silent) {
  var status = $('trend-status');
  status.classList.remove('hidden');
  status.innerHTML = '<span class="dot"></span> 고조회수 쇼츠를 분석하고 있습니다...';
  var work;
  if (state.online) {
    work = api('/api/trends/analyze', {
      method: 'POST',
      body: JSON.stringify({ max_results: 6, region_code: 'KR', use_llm: true })
    }, 90000).catch(function (error) {
      if (!silent) toast('서버 분석 실패 → 데모 데이터로 표시합니다.');
      return null;
    });
  } else {
    work = Promise.resolve(null);
  }
  return work.then(function (trend) {
    renderTrend(trend || buildDemoTrend());
    if (!silent) toast(trend ? '트렌드 분석을 완료했습니다.' : '데모 트렌드 분석을 표시합니다.');
    return state.trend;
  });
}

/* ------------------------------------------------------------ progress */
function beginProgress() {
  $('progress').classList.remove('hidden');
  $('steps').innerHTML = PROGRESS_STEPS.map(function (step, index) {
    return '<li id="pstep-' + index + '">' + escapeHtml(step.label) + '</li>';
  }).join('');
  setProgress(0, '준비 중...');
  $('run').disabled = true;
}
function setProgress(percent, label) {
  var value = Math.max(0, Math.min(100, Math.round(percent)));
  $('bar-fill').style.width = value + '%';
  $('progress-pct').textContent = value + '%';
  if (label) $('progress-title').textContent = label;
  PROGRESS_STEPS.forEach(function (step, index) {
    var el = $('pstep-' + index);
    if (!el) return;
    el.classList.remove('active');
    if (value >= step.at + 12) el.classList.add('done');
    else if (value >= step.at - 6) el.classList.add('active');
  });
}
function endProgress() { $('run').disabled = false; }

/* ------------------------------------------------------------ generation */
function startGeneration() {
  var languages = selectedLanguages();
  if (!languages.length) { toast('제작할 언어를 하나 이상 선택하세요.'); return; }
  var payload = {
    topic: $('topic').value,
    keyword: $('keyword').value.trim() || null,
    duration: Number($('duration').value),
    languages: languages,
    voice_tone: $('voice').value,
    style: $('style').value,
    include_trends: true,
    trend_query: $('keyword').value.trim() || null,
    render_video: true,
    render_audio: true
  };
  beginProgress();
  if (!state.server) { runDemoGeneration(payload, false); return; }
  runServerGeneration(payload).catch(function (error) {
    toast('서버 제작 실패(' + error.message + ') → 데모 결과로 대체합니다.');
    runDemoGeneration(payload, true);
  });
}

function runServerGeneration(payload) {
  setProgress(2, '서버에 제작을 요청하는 중...');
  return api('/api/shorts/generate', { method: 'POST', body: JSON.stringify(payload) }, 30000).then(function (job) {
    state.jobId = job.job_id;
    setProgress(job.progress || 3, job.stage || '작업 대기 중');
    if (job.trend) renderTrend(job.trend);
    return new Promise(function (resolve, reject) {
      var started = Date.now();
      var trendRendered = !!job.trend;
      var settle = function () {
        api('/api/shorts/jobs/' + state.jobId, { method: 'GET' }, 20000).then(function (current) {
          if (current.trend && !trendRendered) { trendRendered = true; renderTrend(current.trend); }
          setProgress(current.progress || 3, current.stage || '제작 중');
          if (current.status === 'done') {
            finishServerResult(current, payload);
            resolve(current);
          } else if (current.status === 'error') {
            reject(new Error(current.error || '서버 제작 실패'));
          } else if (Date.now() - started > 12 * 60 * 1000) {
            reject(new Error('시간 초과'));
          } else {
            state.pollTimer = setTimeout(settle, 1600);
          }
        }).catch(function (error) {
          if (error.status === 404) reject(new Error('서버가 재시작되어 작업이 사라졌습니다'));
          else if (Date.now() - started > 12 * 60 * 1000) reject(error);
          else state.pollTimer = setTimeout(settle, 2500);
        });
      };
      settle();
    });
  });
}

function finishServerResult(job, payload) {
  state.current = {
    topic: currentTopicLabel(),
    topic_key: payload.topic,
    keyword: payload.keyword,
    duration: payload.duration,
    style: payload.style,
    voice: payload.voice_tone,
    languages: payload.languages,
    scripts: job.scripts || {},
    assets: job.assets || {},
    trend_title: (job.trend && job.trend.items && job.trend.items[0] && job.trend.items[0].title) || '',
    trend_why: (job.trend && job.trend.items && job.trend.items[0] && (job.trend.items[0].why_high_views || job.trend.items[0].why || [])[0]) || '',
    warnings: job.warnings || [],
    mode: 'server',
    date: new Date().toLocaleString('ko-KR')
  };
  setProgress(100, '제작 완료');
  displayResult();
  endProgress();
  var hasVideo = Object.keys(state.current.assets).some(function (code) {
    return state.current.assets[code] && state.current.assets[code].video_url;
  });
  toast(hasVideo ? 'MP4까지 준비됐습니다. 미리보기로 확인하고 다운로드 버튼으로 저장하세요.' : '대본과 음성이 준비됐습니다.');
}

function runDemoGeneration(payload, fallback) {
  var trend = state.trend || buildDemoTrend();
  if (!state.trend) renderTrend(trend);
  var scripts = {};
  payload.languages.forEach(function (language) { scripts[language] = demoScript(payload, language); });

  var steps = 0;
  var total = 26;
  clearInterval(runDemoGeneration.timer);
  runDemoGeneration.timer = setInterval(function () {
    steps += 1;
    var percent = Math.min(97, Math.round((steps / total) * 100));
    var label = percent < 10 ? '샘플 트렌드 분석 정리 중...'
      : percent < 32 ? payload.languages.length + '개 언어 대본 작성 중...'
      : percent < 70 ? '현지 표현으로 다듬는 중...'
      : '결과 정리 중...';
    setProgress(percent, label);
    if (steps >= total) {
      clearInterval(runDemoGeneration.timer);
      state.current = {
        topic: currentTopicLabel(), topic_key: payload.topic, keyword: payload.keyword,
        duration: payload.duration, style: payload.style, voice: payload.voice_tone,
        languages: payload.languages, scripts: scripts, assets: {},
        trend_title: (trend.items && trend.items[0] && trend.items[0].title) || '',
        trend_why: (trend.items && trend.items[0] && (trend.items[0].why_high_views || trend.items[0].why || [])[0]) || '',
        warnings: [], mode: 'demo', date: new Date().toLocaleString('ko-KR')
      };
      setProgress(100, '데모 결과 준비 완료');
      displayResult();
      endProgress();
      toast(fallback ? '데모 결과로 대체했습니다. 서버를 연결하면 음성·MP4가 생성됩니다.' : '데모 결과가 준비됐습니다. 서버 연결 시 실제 음성·MP4가 생성됩니다.');
    }
  }, 110);
}

/* -------------------------------------------------------------- results */
function displayResult() {
  var current = state.current;
  if (!current) return;
  $('results').classList.remove('hidden');
  var tag = current.mode === 'server' ? '서버 제작' : '데모 결과';
  $('result-summary').innerHTML =
    '<div class="result-line"><b>' + escapeHtml(current.topic) + '</b><span class="badge ' + (current.mode === 'server' ? 'live' : 'sample') + '">' + tag + '</span></div>' +
    '<div class="result-meta">' + current.duration + '초 · ' + (STYLE_NAMES[current.style] || current.style || '') +
    ' · ' + escapeHtml(current.voice ? (VOICE_NAMES[current.voice] || current.voice) : '') +
    ' · ' + current.languages.length + '개 언어</div>';

  var trendBox = $('result-trend');
  if (current.trend_title) {
    trendBox.classList.remove('hidden');
    trendBox.innerHTML = '<b>트렌드 반영</b><p>“' + escapeHtml(current.trend_title) + '”</p>' +
      (current.trend_why ? '<p class="muted">' + escapeHtml(current.trend_why) + '</p>' : '');
  } else {
    trendBox.classList.add('hidden');
  }

  $('result-tabs').innerHTML = current.languages.map(function (language) {
    var meta = DEMO_LANGS[language] || { name: language, flag: '' };
    return '<button class="tab" data-lang="' + language + '">' + meta.flag + ' ' + escapeHtml(meta.name) + '</button>';
  }).join('');
  Array.prototype.slice.call(document.querySelectorAll('.tab')).forEach(function (button) {
    button.addEventListener('click', function () {
      state.currentLang = button.dataset.lang;
      renderScript();
    });
  });
  state.currentLang = current.languages[0];
  renderScript();
  $('results').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderScript() {
  var current = state.current;
  var language = state.currentLang;
  var script = current.scripts[language];
  Array.prototype.slice.call(document.querySelectorAll('.tab')).forEach(function (button) {
    button.classList.toggle('active', button.dataset.lang === language);
  });
  if (!script) { $('script-output').textContent = '선택한 언어의 대본이 없습니다.'; return; }
  var scenes = scenesFor(script, current.topic_key, language);
  var bodyCount = 0;
  var rows = scenes.map(function (scene) {
    var order = 0;
    if (scene.role === 'body') { bodyCount += 1; order = bodyCount; }
    return sceneRow(scene, order);
  }).join('');
  var tags = (script.hashtags || []).map(function (tag) { return '<span class="tag">' + escapeHtml(tag) + '</span>'; }).join('');
  var sourceLabel = script.source === 'llm' ? 'LLM 작성' : script.source === 'demo' ? '데모 대본' : '기본 템플릿';
  $('script-output').innerHTML =
    '<div class="script-head"><h3>' + escapeHtml(script.title) + '</h3><span class="badge tiny">' + sourceLabel + '</span></div>' +
    '<div class="block"><b>장면별 대본 · B-ROLL</b><div class="scene-list">' +
    (rows || '<p class="muted">장면 정보가 없습니다.</p>') + '</div></div>' +
    '<div class="block"><b>설명</b><p class="pre">' + escapeHtml(script.description) + '</p></div>' +
    '<div class="chips">' + tags + '</div>' +
    '<p class="muted">' + scenes.length + '개 장면' +
    (script.estimated_seconds ? ' · 예상 길이 ' + script.estimated_seconds + '초' : '') +
    (state.current.mode === 'demo' ? ' · 서버를 연결하면 이 장면들로 실제 영상이 만들어집니다.' : '') + '</p>';
  renderAssets(language);
}

function renderAssets(language) {
  var box = $('result-assets');
  var asset = (state.current.assets || {})[language];
  if (!asset) {
    box.classList.add('hidden');
    box.innerHTML = '';
    return;
  }
  box.classList.remove('hidden');
  var parts = ['<div class="assets-head"><b>' + escapeHtml(asset.language_name || language) + ' 결과물</b>' +
    (asset.duration_sec ? '<span class="muted">' + asset.duration_sec + '초</span>' : '') + '</div>'];

  if (asset.video_url) {
    parts.push(
      '<div class="preview-wrap"><video class="preview" controls playsinline preload="metadata"' +
      (asset.poster_url ? ' poster="' + escapeHtml(asset.poster_url) + '"' : '') +
      ' src="' + escapeHtml(asset.video_url) + '"></video></div>'
    );
    parts.push('<div class="asset-actions">' +
      '<button class="primary small" data-download-url="' + escapeHtml(asset.video_download_url || asset.video_url) + '"' +
      ' data-download-name="' + escapeHtml(asset.video_filename || 'shorts-maker.mp4') + '"' +
      ' data-download-mime="video/mp4">⬇ MP4 다운로드</button>' +
      '<button class="secondary small" data-open-url="' + escapeHtml(asset.video_url) + '">미리보기 열기</button>' +
      '</div>');
  }

  if (asset.audio_url) {
    parts.push('<div class="asset-row"><span>나레이션 음성</span>' +
      '<span class="row-actions">' +
      '<button class="secondary small" data-open-url="' + escapeHtml(asset.audio_url) + '">재생</button>' +
      '<button class="secondary small" data-download-url="' + escapeHtml(asset.audio_download_url || asset.audio_url) + '"' +
      ' data-download-name="' + escapeHtml(asset.audio_filename || 'shorts-maker.mp3') + '"' +
      ' data-download-mime="audio/mpeg">다운로드</button></span></div>');
  }

  if (!asset.video_url && !asset.audio_url) {
    parts.push('<p class="muted">이 모드에서는 음성·영상 파일이 생성되지 않습니다. 서버를 연결하면 장면별 B-roll로 MP4까지 제작됩니다.</p>');
  }

  var scenes = asset.scenes || [];
  if (scenes.length) {
    var list = scenes.slice(0, 12).map(function (scene) {
      var media = scene.broll || {};
      var author = media.author ? ' · ' + escapeHtml(media.author) : '';
      var link = media.page_url
        ? ' <button class="text-link" data-open-url="' + escapeHtml(media.page_url) + '">원본</button>' : '';
      return '<li><b>' + ((scene.index || 0) + 1) + '.</b> ' + escapeHtml(providerLabel(media.provider)) +
        (media.kind ? ' ' + (media.kind === 'video' ? '영상' : '사진') : '') + author + link +
        '<small>' + escapeHtml((scene.keywords || []).slice(0, 2).join(' · ')) + '</small></li>';
    }).join('');
    parts.push('<details class="scene-sources"><summary>장면별 B-roll 출처 ' + scenes.length + '개</summary><ul>' + list + '</ul>' +
      '<p class="muted">Pexels·Pixabay 라이선스와 Openverse·Wikimedia(CC) 표기를 확인하고 게시하세요.</p></details>');
  }

  if (asset.note) parts.push('<p class="warn">' + escapeHtml(asset.note) + '</p>');
  box.innerHTML = parts.join('');
  bindDynamicActions();
}

/* --------------------------------------------------------------- actions */
function scriptText(language) {
  var script = state.current.scripts[language];
  if (!script) return '';
  var lines = [
    '[제목] ' + script.title,
    '[훅] ' + script.hook,
    '[본문]',
    (script.body || []).map(function (line, index) { return ' ' + (index + 1) + '. ' + line; }).join('\n'),
    '[마무리] ' + script.cta,
    '[설명] ' + script.description,
    '[해시태그] ' + (script.hashtags || []).join(' ')
  ];
  var scenes = scenesFor(script, state.current.topic_key, language);
  if (scenes.length) {
    lines.push('');
    lines.push('[장면별 B-roll]');
    scenes.forEach(function (scene) {
      lines.push(' ' + formatClock(scene.start) + '~' + formatClock(scene.end) + '  ' +
        (scene.keywords || []).join(' / ') + (scene.motion_label ? '  (' + scene.motion_label + ')' : ''));
    });
  }
  return lines.join('\n');
}

function copyCurrent() {
  if (!state.current) return;
  var text = scriptText(state.currentLang);
  var done = function () { toast('대본을 복사했습니다.'); };
  try {
    if (window.AndroidBridge && window.AndroidBridge.copyText) { window.AndroidBridge.copyText(text); done(); return; }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { toast('복사를 지원하지 않는 환경입니다.'); });
      return;
    }
    toast('복사를 지원하지 않는 환경입니다.');
  } catch (e) { toast('복사에 실패했습니다.'); }
}

function downloadResult() {
  if (!state.current) return;
  var current = state.current;
  var head = 'SHORTS MAKER AI v0.4 · 제작 결과\n' +
    '주제: ' + current.topic + '\n길이: ' + current.duration + '초\n스타일: ' + (STYLE_NAMES[current.style] || '') +
    '\n모드: ' + (current.mode === 'server' ? '서버 제작' : '데모') + '\n생성: ' + current.date + '\n\n';
  var body = current.languages.map(function (language) {
    var script = current.scripts[language];
    var asset = (current.assets || {})[language];
    return '===== ' + ((DEMO_LANGS[language] || {}).name || language) + ' =====\n' + scriptText(language) +
      (asset && (asset.video_download_url || asset.video_url) ? '\nMP4 다운로드: ' + (asset.video_download_url || asset.video_url) : '') +
      (asset && (asset.audio_download_url || asset.audio_url) ? '\n음성 다운로드: ' + (asset.audio_download_url || asset.audio_url) : '');
  }).join('\n\n');
  var content = head + body;
  try {
    if (window.AndroidBridge && window.AndroidBridge.saveTextFile) {
      window.AndroidBridge.saveTextFile('shorts-maker-result.txt', content);
      toast('다운로드 폴더에 저장했습니다.');
      return;
    }
  } catch (e) {}
  var link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([content], { type: 'text/plain;charset=utf-8' }));
  link.download = 'shorts-maker-result.txt';
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
}

function openExternal(url) {
  try {
    if (window.AndroidBridge && window.AndroidBridge.openExternal) { window.AndroidBridge.openExternal(url); return; }
  } catch (e) {}
  window.open(url, '_blank');
}

/* MP4·음성 내려받기: 안드로이드 WebView의 <a download>는 동작하지 않으므로
   네이티브 DownloadManager(AndroidBridge.downloadFile)를 먼저 사용하고,
   일반 브라우저에서는 <a download> + 서버의 attachment 응답으로 저장한다. */
function downloadAsset(url, filename, mime) {
  if (!url) { toast('내려받을 파일이 아직 없습니다.'); return; }
  var name = filename || 'shorts-maker.mp4';
  try {
    if (window.AndroidBridge && window.AndroidBridge.downloadFile) {
      window.AndroidBridge.downloadFile(url, name, mime || '');
      toast('다운로드를 시작했습니다. 알림에서 진행률을 확인하세요.');
      return;
    }
  } catch (e) {}
  try {
    var link = document.createElement('a');
    link.href = url;
    link.download = name;
    link.rel = 'noopener';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    toast('다운로드를 시작했습니다. 저장 위치를 확인하세요.');
  } catch (e) {
    openExternal(url);
  }
}

function saveProject() {
  if (!state.current) return;
  var items = [];
  try { items = JSON.parse(localStorage.getItem(PROJECTS_KEY) || '[]'); } catch (e) { items = []; }
  items.unshift(state.current);
  try {
    localStorage.setItem(PROJECTS_KEY, JSON.stringify(items.slice(0, 30)));
    renderSaved();
    toast('이 기기의 작업실에 저장했습니다.');
  } catch (e) {
    toast('저장 공간이 부족합니다. 오래된 기록을 지워주세요.');
  }
}

function renderSaved() {
  var items = [];
  try { items = JSON.parse(localStorage.getItem(PROJECTS_KEY) || '[]'); } catch (e) { items = []; }
  var box = $('saved-list');
  if (!items.length) { box.className = 'empty'; box.textContent = '아직 저장된 프로젝트가 없습니다.'; return; }
  box.className = '';
  box.innerHTML = items.map(function (project, index) {
    var names = (project.languages || []).map(function (code) { return (DEMO_LANGS[code] || {}).name || code; }).join(', ');
    return '<div class="saved-item"><div><b>' + escapeHtml(project.topic) + '</b>' +
      '<small>' + escapeHtml(project.date) + ' · ' + escapeHtml(names) + ' · ' + (project.mode === 'server' ? '서버' : '데모') + '</small></div>' +
      '<button class="secondary" data-open="' + index + '">열기</button></div>';
  }).join('');
  Array.prototype.slice.call(box.querySelectorAll('[data-open]')).forEach(function (button) {
    button.addEventListener('click', function () {
      var project = items[Number(button.dataset.open)];
      if (!project) return;
      state.current = project;
      state.currentLang = (project.languages || ['ko'])[0];
      displayResult();
    });
  });
}

function bindDynamicActions() {
  Array.prototype.slice.call(document.querySelectorAll('[data-open-url]')).forEach(function (button) {
    if (button.dataset.bound) return;
    button.dataset.bound = '1';
    button.addEventListener('click', function () { openExternal(button.dataset.openUrl); });
  });
  Array.prototype.slice.call(document.querySelectorAll('[data-download-url]')).forEach(function (button) {
    if (button.dataset.bound) return;
    button.dataset.bound = '1';
    button.addEventListener('click', function () {
      downloadAsset(button.dataset.downloadUrl, button.dataset.downloadName, button.dataset.downloadMime);
    });
  });
  Array.prototype.slice.call(document.querySelectorAll('[data-angle]')).forEach(function (button) {
    if (button.dataset.bound) return;
    button.dataset.bound = '1';
    button.addEventListener('click', function () {
      $('keyword').value = button.dataset.angle;
      toast('키워드로 넣었습니다. 제작 설정을 확인하세요.');
      $('keyword').scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
  });
}

/* ------------------------------------------------------------------ boot */
function boot() {
  var savedServer = '';
  try { savedServer = localStorage.getItem(SERVER_KEY) || ''; } catch (e) {}
  if (savedServer) $('server-url').value = savedServer;

  $('server-save').addEventListener('click', function () { checkServer({}); });
  $('server-url').addEventListener('change', function () { checkServer({ silent: true }); });
  $('trend-run').addEventListener('click', function () { runTrend(false); });
  $('run').addEventListener('click', startGeneration);
  $('save').addEventListener('click', saveProject);
  $('copy').addEventListener('click', copyCurrent);
  $('download').addEventListener('click', downloadResult);
  $('clear').addEventListener('click', function () {
    if (confirm('저장된 작업을 모두 삭제할까요?')) {
      try { localStorage.removeItem(PROJECTS_KEY); } catch (e) {}
      renderSaved();
      toast('작업 기록을 삭제했습니다.');
    }
  });

  bindDynamicActions();
  renderSaved();
  applyMode();
  if (state.server || savedServer) checkServer({ silent: true });

  if ('serviceWorker' in navigator && location.protocol.indexOf('http') === 0) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register('./sw.js').catch(function () {});
    });
  }
}

document.addEventListener('DOMContentLoaded', boot);
