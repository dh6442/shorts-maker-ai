/* SHORTS MAKER AI v0.3 — offline demo data (no server, no network).
   Keeps the APK useful without API keys: sample trend analysis + hand-written
   scripts in 한국어 / ไทย / 日本語 / English / Español. */
const DEMO_LANGS = {
  ko: { name: '한국어', local: '한국어', flag: '🇰🇷', tags: ['#쇼츠', '#상식', '#정보'] },
  th: { name: '태국어', local: 'ไทย', flag: '🇹🇭', tags: ['#ช็อตส์', '#ความรู้', '#สาระน่ารู้'] },
  ja: { name: '일본어', local: '日本語', flag: '🇯🇵', tags: ['#ショート', '#雑学', '#豆知識'] },
  en: { name: '영어', local: 'English', flag: '🇺🇸', tags: ['#shorts', '#didyouknow', '#facts'] },
  es: { name: '스페인어', local: 'Español', flag: '🌎', tags: ['#shorts', '#sabiasque', '#datoscuriosos'] }
};

const DEMO_TOPICS = {
  auto: { ko: '요즘 가장 많이 보는 쇼츠', th: 'คลิปสั้นที่คนดูมากที่สุดตอนนี้', ja: 'いま最も見られているショート', en: 'the short videos everyone is watching right now', es: 'los videos cortos más vistos de ahora' },
  facts: { ko: '세계의 신기한 사실', th: 'เรื่องจริงสุดแปลกจากทั่วโลก', ja: '世界の不思議な事実', en: 'weird facts from around the world', es: 'datos curiosos del mundo' },
  daily: { ko: '일상 속 생활 정보', th: 'เรื่องน่ารู้ในชีวิตประจำวัน', ja: '暮らしの生活情報', en: 'everyday life hacks', es: 'trucos para la vida diaria' },
  science: { ko: '과학·기술 이야기', th: 'เรื่องวิทยาศาสตร์และเทคโนโลยี', ja: '科学とテクノロジーの話', en: 'science and technology', es: 'ciencia y tecnología' },
  history: { ko: '역사·미스터리', th: 'ประวัติศาสตร์และเรื่องลึกลับ', ja: '歴史とミステリー', en: 'history and mysteries', es: 'historia y misterios' },
  animals: { ko: '동물·자연', th: 'สัตว์และธรรมชาติ', ja: '動物と自然', en: 'animals and nature', es: 'animales y naturaleza' },
  money: { ko: '돈·경제·재테크 기초', th: 'เรื่องเงินและการออม', ja: 'お金と資産形成の基本', en: 'money and saving basics', es: 'dinero y ahorro básico' },
  health: { ko: '건강·생활습관', th: 'สุขภาพและนิสัยการใช้ชีวิต', ja: '健康と生活習慣', en: 'health and daily habits', es: 'salud y hábitos diarios' }
};

const DEMO_TEMPLATES = {
  ko: {
    informative: {
      hook: '{topic}, 정말 알고 계셨나요?',
      body: ['우리가 무심코 지나치는 이 주제에는 생각보다 정교한 이유가 숨어 있습니다.', "핵심은 '신기하다'가 아니라 '왜 그런가'입니다. 이유를 알면 훨씬 오래 기억에 남습니다.", '먼저 확인할 것은 숫자와 조건입니다. 같은 사실도 조건이 바뀌면 결론이 달라집니다.', '전문가들이 공통으로 말하는 건 예외보다 규칙을 먼저 보라는 것입니다.'],
      cta: '도움이 됐다면 저장해 두고, 다음 영상에서 더 깊이 파보겠습니다.',
      title: '{topic} — 30초로 정리'
    },
    story: {
      hook: '{topic}. 처음엔 아무도 믿지 않았습니다.',
      body: ['처음 이 이야기가 나왔을 때, 사람들은 대부분 웃어넘겼습니다.', '그런데 한 사람이 직접 확인해 보겠다고 나섰고, 결과는 예상과 달랐습니다.', '기록이 남아 있었고, 그 기록은 우리가 알고 있던 상식과 정면으로 부딪혔습니다.', '결국 중요한 건 사실 자체보다, 우리가 얼마나 쉽게 단정하는가였습니다.'],
      cta: '결말이 궁금했다면 저장하고, 다음 이야기도 들어보세요.',
      title: '{topic}, 아무도 몰랐던 이야기'
    },
    list: {
      hook: '{topic}, 딱 세 가지만 기억하세요.',
      body: ['첫째, 가장 중요한 조건부터 확인하세요. 조건을 놓치면 결론이 뒤집힙니다.', '둘째, 예외보다 규칙을 보세요. 규칙을 알면 처음 보는 상황에도 대응할 수 있습니다.', '셋째, 숫자로 비교하세요. 느낌보다 숫자가 훨씬 정확합니다.', '이 세 가지만 지켜도 같은 정보를 두 배로 활용할 수 있습니다.'],
      cta: '저장해 두고 필요할 때 다시 보세요.',
      title: '{topic} 3가지, 이것만 보세요'
    }
  },
  th: {
    informative: {
      hook: '{topic} — เรื่องนี้หลายคนยังไม่รู้',
      body: ['สิ่งที่เรามองข้ามไปในทุกวัน บางครั้งมีเหตุผลที่น่าสนใจซ่อนอยู่', 'ประเด็นสำคัญไม่ใช่ว่ามันแปลก แต่คือทำไมมันถึงเกิดขึ้น', 'เริ่มจากตัวเลขและเงื่อนไขก่อน เพราะถ้าเงื่อนไขเปลี่ยน คำตอบก็เปลี่ยน', 'ผู้เชี่ยวชาญมักบอกให้ดูที่กฎก่อน ไม่ใช่ข้อยกเว้น'],
      cta: 'ถ้าชอบคลิปนี้ กดบันทึกไว้ แล้วรอตอนต่อไปนะครับ',
      title: '{topic} — สรุปใน 30 วินาที'
    },
    story: {
      hook: '{topic} ตอนแรกไม่มีใครเชื่อเรื่องนี้',
      body: ['เมื่อเรื่องนี้ถูกเล่าครั้งแรก คนส่วนใหญ่หัวเราะและไม่สนใจ', 'แต่มีคนหนึ่งตัดสินใจลองตรวจสอบด้วยตัวเอง และผลออกมาไม่เหมือนที่คิด', 'มีบันทึกเหลืออยู่ และบันทึกนั้นขัดกับสิ่งที่เรารู้กันมาโดยตลอด', 'สุดท้ายสิ่งสำคัญไม่ใช่ตัวข้อเท็จจริง แต่อยู่ที่เราเชื่ออะไรเร็วเกินไป'],
      cta: 'ถ้าอยากรู้ตอนจบ กดบันทึกและติดตามไว้เลย',
      title: '{topic} เรื่องที่ไม่มีใครรู้'
    },
    list: {
      hook: '{topic} จำแค่ 3 ข้อก็พอ',
      body: ['ข้อแรก เช็กเงื่อนไขที่สำคัญที่สุดก่อน เพราะถ้าพลาดข้อสรุปจะกลับกัน', 'ข้อสอง ดูที่กฎไม่ใช่ข้อยกเว้น เพราะกฎช่วยให้รับมือสถานการณ์ใหม่ได้', 'ข้อสาม เปรียบเทียบด้วยตัวเลข ไม่ใช่ความรู้สึก', 'แค่สามข้อนี้ก็ใช้ข้อมูลเดิมได้คุ้มขึ้นเป็นเท่าตัว'],
      cta: 'บันทึกไว้แล้วกลับมาดูใหม่เมื่อจำเป็นนะครับ',
      title: '{topic} 3 ข้อที่ต้องรู้'
    }
  },
  ja: {
    informative: {
      hook: '{topic}、実は知らない人が多いんです',
      body: ['毎日なにげなく見過ごしていることにも、面白い理由が隠れています。', '大切なのは「珍しい」ことではなく「なぜそうなるのか」を知ることです。', 'まず数字と条件を確認しましょう。条件が変われば答えも変わります。', '専門家は例外よりルールを先に見るように言います。'],
      cta: '役に立ったら保存して、次の動画も見てください。',
      title: '{topic} — 30秒でまとめ'
    },
    story: {
      hook: '{topic}。最初は誰も信じていませんでした。',
      body: ['この話が初めて出たとき、ほとんどの人は笑って聞き流しました。', 'ところが一人が自分で確かめると決めて、結果は予想と違いました。', '記録が残っていて、それは私たちの常識と正面からぶつかりました。', '結局大切なのは事実そのものより、私たちがどれほどすぐ決めつけるかです。'],
      cta: '続きが気になったら保存して、次の話も聞いてください。',
      title: '{topic}、誰も知らなかった話'
    },
    list: {
      hook: '{topic}、覚えるのは3つだけです',
      body: ['1つ目、いちばん大事な条件から確認しましょう。条件を外すと結論が逆になります。', '2つ目、例外よりルールを見てください。ルールを知れば初めての場面にも対応できます。', '3つ目、感覚ではなく数字で比べましょう。数字のほうがずっと正確です。', 'この3つだけ守れば、同じ情報を2倍活用できます。'],
      cta: '保存して、必要なときにまた見てください。',
      title: '{topic} 3つのポイント'
    }
  },
  en: {
    informative: {
      hook: 'Nobody talks about this side of {topic}.',
      body: ['We scroll past it every day, but there is a surprisingly precise reason behind it.', "The interesting part isn't that it's strange. It's understanding why it happens.", 'Start with the numbers and the conditions. Change the condition and the answer changes.', 'Experts usually look at the rule first, not the exception.'],
      cta: 'Save this if it helped, and follow for the next one.',
      title: '{topic} — explained in 30 seconds'
    },
    story: {
      hook: 'At first, nobody believed this story about {topic}.',
      body: ['When the story first came out, most people laughed and moved on.', 'Then one person decided to check it themselves, and the result was not what anyone expected.', 'There was a record left behind, and it directly contradicted what we thought we knew.', "In the end the point isn't the fact itself. It's how quickly we jump to conclusions."],
      cta: 'Save this if you want the ending, and follow for the next story.',
      title: '{topic}: the story nobody knew'
    },
    list: {
      hook: 'Only three things matter about {topic}.',
      body: ['One: check the most important condition first. Miss it and the answer flips.', 'Two: look at the rule, not the exception. Rules let you handle situations you have never seen.', 'Three: compare with numbers, not feelings. Numbers are far more accurate.', 'Keep these three and the same information works twice as hard for you.'],
      cta: 'Save this and come back when you need it.',
      title: '3 things to know about {topic}'
    }
  },
  es: {
    informative: {
      hook: 'Nadie te cuenta este lado de {topic}.',
      body: ['Lo vemos todos los días, pero detrás hay una razón sorprendentemente precisa.', 'Lo interesante no es que sea raro, sino entender por qué ocurre.', 'Empieza por los números y las condiciones: si cambian, la respuesta cambia.', 'Los expertos miran primero la regla, no la excepción.'],
      cta: 'Guarda este video si te sirvió y sígueme para el siguiente.',
      title: '{topic} — explicado en 30 segundos'
    },
    story: {
      hook: 'Al principio nadie creía esta historia sobre {topic}.',
      body: ['Cuando salió la historia, casi todos se rieron y siguieron con lo suyo.', 'Hasta que una persona decidió comprobarlo por su cuenta, y el resultado no fue el esperado.', 'Había un registro que contradecía todo lo que creíamos saber.', 'Al final lo importante no es el dato, sino lo rápido que sacamos conclusiones.'],
      cta: 'Guarda el video si quieres el final y sígueme para la próxima historia.',
      title: '{topic}: la historia que nadie conocía'
    },
    list: {
      hook: 'Solo tres cosas importan sobre {topic}.',
      body: ['Uno: revisa primero la condición más importante. Si la fallas, la respuesta se invierte.', 'Dos: mira la regla, no la excepción. Las reglas sirven incluso en situaciones nuevas.', 'Tres: compara con números, no con sensaciones. Los números son mucho más exactos.', 'Con estas tres, la misma información te rinde el doble.'],
      cta: 'Guárdalo y vuelve cuando lo necesites.',
      title: '3 cosas sobre {topic}'
    }
  }
};

/* Sample high-view shorts: numbers are illustrative, clearly labelled in the UI. */
const DEMO_TRENDS = {
  items: [
    { rank: 1, title: '이 동물은 3년 동안 아무것도 먹지 않습니다', channel: '자연 다큐 한 조각', views: '1,270만', duration: 24, hook: '숫자·리스트형', topic: '동물·자연', score: 2.4,
      why: ['첫 문장에 숫자(3년)를 던져 정보의 크기를 약속합니다.', '24초 짧은 길이 — 완주율이 높아 재노출에 유리합니다.', '댓글 "진짜?"를 부르는 반전 구조가 참여율을 끌어올렸습니다.'] },
    { rank: 2, title: '문어의 심장은 3개일까? 과학자들도 놀란 이유', channel: '데일리 사이언스', views: '842만', duration: 28, hook: '질문형', topic: '과학·기술', score: 1.8,
      why: ['질문형 제목으로 첫 3초에 호기심을 엽니다.', '28초 안에 결론까지 도달해 중반 이탈이 적습니다.', '태그 대신 자막으로 핵심 단어를 반복 노출했습니다.'] },
    { rank: 3, title: '아이폰 배터리 오래 쓰는 설정 5가지', channel: '테크 꿀팁', views: '650만', duration: 52, hook: '숫자·리스트형', topic: '일상·생활', score: 1.5,
      why: ['저장·공유를 부르는 실용 리스트라 반복 시청이 많습니다.', '52초라도 항목이 5개라 이탈 지점이 분산됩니다.', '첫 화면에 결론(설정 화면)을 먼저 보여줍니다.'] },
    { rank: 4, title: '월급 300만원인데 100만원 모으는 법 3가지', channel: '1분 재테크', views: '512만', duration: 41, hook: '숫자·리스트형', topic: '돈·경제', score: 1.2,
      why: ['구체적 숫자(300/100)로 타깃 시청자를 즉시 특정합니다.', '41초 한 가지 메시지에 집중했습니다.', '마지막 1초 질문으로 댓글 참여를 유도합니다.'] },
    { rank: 5, title: '역사상 가장 짧았던 전쟁, 38분 만에 끝났습니다', channel: '역사 한 스푼', views: '398만', duration: 33, hook: '호기심 자극형', topic: '역사·미스터리', score: 1.1,
      why: ['결말을 먼저 말하고 과정을 되짚는 역순 구성입니다.', '33초로 짧아 완주율이 높습니다.', '지도·연도 등 시각 자료가 자막과 겹쳐 이해를 돕습니다.'] },
    { rank: 6, title: '아침에 물 한 잔, 정말 효과 있을까?', channel: '건강한 하루', views: '231만', duration: 47, hook: '질문형', topic: '건강·습관', score: 0.9,
      why: ['누구나 궁금했지만 물어보지 않던 질문입니다.', '찬반을 함께 제시해 댓글 토론을 만들었습니다.', '47초지만 결론을 15초에 먼저 말해 이탈을 줄였습니다.'] }
  ],
  insights: [
    { title: '첫 3초의 공식', detail: '상위 6개 중 4개가 질문 또는 숫자로 시작합니다. 첫 문장에 궁금증을 남기세요.' },
    { title: '짧게, 한 가지만', detail: '35초 이하가 절반 이상입니다. 정보를 3개 넣기보다 하나를 끝까지 파고들 때 완주율이 올라갑니다.' },
    { title: '저장을 부르는 마무리', detail: "마지막 1초에 '저장' 또는 질문을 넣은 영상의 댓글 비율이 평균보다 높습니다." }
  ],
  summary: '최근 3주간 고조회수 쇼츠를 표본으로 삼은 샘플 분석입니다. 서버를 연결하면 실제 유튜브 데이터로 바뀝니다.'
};
