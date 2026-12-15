const $=id=>document.getElementById(id);
const langNames={ko:'한국어',ja:'日本語',es:'Español',fr:'Français'};
const topicNames={auto:'AI 트렌드 주제 제안',facts:'세계의 신기한 사실·상식',daily:'일상 속 생활 정보',science:'과학·기술 이야기',history:'역사·미스터리',animals:'동물·자연',money:'돈·경제·재테크 기초',health:'건강·생활습관'};
let current=null,currentLang='ko';
const steps=['주제 및 트렌드 조사 준비','시청자 관심 요소와 구성 기획','독창적인 한국어 대본 작성','선택 언어별 현지화','장면·자막·나레이션 구성','게시 제목과 설명 생성','결과 검수 및 정리'];
function topicText(){return $('keyword').value.trim()||topicNames[$('topic').value]}
function makeScripts(topic,duration,langs,voice){
 const base={
 ko:`[오프닝 · 0~3초]\n잠깐, ${topic}에 대해 알고 있었나요?\n\n[전개 · 3~${duration==='30초'?'22':duration==='45초'?'35':'48'}초]\n우리가 무심코 지나치는 이 주제에는 생각보다 흥미로운 이야기가 숨어 있습니다. 먼저 가장 중요한 사실부터 살펴볼게요. 핵심은 단순히 신기하다는 데 있는 것이 아니라, 왜 그런 일이 일어나는지 이해하는 데 있습니다.\n\n[마무리]\n오늘 내용이 흥미로웠다면 저장해 두세요. 다음 영상에서도 더 재미있는 이야기를 전해드릴게요.`,
 ja:`【冒頭】\n${topic}について、知っていましたか？\n\n【本編】\n何気なく見過ごしていることにも、実は興味深い話が隠れています。まず大切なポイントから見ていきましょう。面白いのは、ただ珍しいということだけではなく、なぜそうなるのかを知ることです。\n\n【締め】\n面白いと思ったら、ぜひ保存してください。次の動画でも საინტერესოな話をお届けします。`.replace('საინტერესო','興味深い'),
 es:`[INICIO]\n¿Sabías algo interesante sobre ${topic}?\n\n[DESARROLLO]\nA veces pasamos por alto detalles que esconden historias sorprendentes. Vamos a conocer primero el dato más importante. Lo interesante no es solo que sea curioso, sino entender por qué sucede.\n\n[CIERRE]\nSi te gustó, guarda este video. Nos vemos en el próximo con otro dato fascinante.`,
 fr:`[INTRODUCTION]\nConnaissez-vous ce fait étonnant sur ${topic} ?\n\n[DÉVELOPPEMENT]\nNous passons parfois à côté de détails qui cachent des histoires fascinantes. Découvrons d'abord l'idée essentielle. Le plus intéressant n'est pas seulement le côté surprenant, mais aussi de comprendre pourquoi cela arrive.\n\n[CONCLUSION]\nSi cette vidéo vous a plu, enregistrez-la. À très bientôt pour une nouvelle découverte.`
 };
 const scripts={};langs.forEach(l=>scripts[l]=base[l]);
 return scripts;
}
function showToast(msg){$('toast').textContent=msg;$('toast').classList.add('show');setTimeout(()=>$('toast').classList.remove('show'),2400)}
function renderScript(){const text=current.scripts[currentLang]||'선택한 언어의 대본이 없습니다.';$('script-output').textContent=text;document.querySelectorAll('.tab').forEach(b=>b.classList.toggle('active',b.dataset.lang===currentLang))}
function renderSaved(){let items=JSON.parse(localStorage.getItem('shortsProjects')||'[]');$('saved-list').innerHTML=items.length?items.map((p,i)=>`<div class="saved-item"><div><b>${escapeHtml(p.topic)}</b><small>${p.date} · ${p.languages.map(x=>langNames[x]).join(', ')}</small></div><button class="secondary" data-open="${i}">열기</button></div>`).join(''):'아직 저장된 프로젝트가 없습니다.';document.querySelectorAll('[data-open]').forEach(b=>b.addEventListener('click',()=>{const p=items[+b.dataset.open];current=p;currentLang=p.languages[0];displayResult();window.scrollTo({top:$('results').offsetTop-75,behavior:'smooth'})}))}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function displayResult(){ $('results').classList.remove('hidden');$('result-summary').textContent=`주제: ${current.topic} · 길이: ${current.duration} · 나레이션 톤: ${current.voice} · 언어 ${current.languages.length}개`; $('result-tabs').innerHTML=current.languages.map(l=>`<button class="tab" data-lang="${l}">${langNames[l]}</button>`).join('');document.querySelectorAll('.tab').forEach(b=>b.addEventListener('click',()=>{currentLang=b.dataset.lang;renderScript()}));renderScript(); }
$('run').addEventListener('click',()=>{
 const langs=[...document.querySelectorAll('.language-grid input:checked')].map(x=>x.value);if(!langs.length){showToast('제작할 언어를 하나 이상 선택하세요.');return}
 $('run').disabled=true;$('progress').classList.remove('hidden');$('steps').innerHTML=steps.map((s,i)=>`<li id="step-${i}">${s}</li>`).join('');let n=0;
 const timer=setInterval(()=>{if(n>0)$(`step-${n-1}`).classList.add('done');if(n<steps.length){$(`step-${n}`).classList.add('active');$('progress-title').textContent=steps[n];$('progress-pct').textContent=Math.round((n+1)/steps.length*100)+'%';$('bar-fill').style.width=((n+1)/steps.length*100)+'%';n++}else{clearInterval(timer);current={topic:topicText(),duration:$('duration').value,quantity:$('quantity').value,voice:$('voice').value,languages:langs,scripts:makeScripts(topicText(),$('duration').value,langs,$('voice').value),date:new Date().toLocaleString('ko-KR')};currentLang=langs[0];$('progress-title').textContent='데모 결과 준비 완료';$('run').disabled=false;displayResult();showToast('데모 제작 결과가 준비됐습니다. 실제 AI 제작은 서버 연결이 필요합니다.');$('results').scrollIntoView({behavior:'smooth',block:'start'})}},420);
});
$('save').addEventListener('click',()=>{if(!current)return;let items=JSON.parse(localStorage.getItem('shortsProjects')||'[]');items.unshift(current);localStorage.setItem('shortsProjects',JSON.stringify(items.slice(0,30)));renderSaved();showToast('이 기기의 작업실에 저장했습니다.')});
$('copy').addEventListener('click',async()=>{if(!current)return;try{if(window.AndroidBridge&&window.AndroidBridge.copyText){window.AndroidBridge.copyText(current.scripts[currentLang]);showToast('대본을 복사했습니다.')}else{await navigator.clipboard.writeText(current.scripts[currentLang]);showToast('대본을 복사했습니다.')}}catch{showToast('복사를 지원하지 않는 환경입니다.')}});
$('download').addEventListener('click',()=>{if(!current)return;const body=`SHORTS MAKER AI · 제작 결과\n주제: ${current.topic}\n길이: ${current.duration}\n언어: ${current.languages.map(x=>langNames[x]).join(', ')}\n\n`+current.languages.map(l=>`===== ${langNames[l]} =====\n${current.scripts[l]}`).join('\n\n');if(window.AndroidBridge&&window.AndroidBridge.saveTextFile){window.AndroidBridge.saveTextFile('shorts-maker-script.txt',body);showToast('다운로드 폴더에 저장했습니다.')}else{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([body],{type:'text/plain;charset=utf-8'}));a.download='shorts-maker-script.txt';a.click();URL.revokeObjectURL(a.href)}});
$('clear').addEventListener('click',()=>{if(confirm('저장된 작업을 모두 삭제할까요?')){localStorage.removeItem('shortsProjects');renderSaved();showToast('작업 기록을 삭제했습니다.')}});
renderSaved();
if('serviceWorker' in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('./sw.js').catch(()=>{}));
