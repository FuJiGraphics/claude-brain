import { expect, test } from 'claude-code/testing'

const memory = { rel: 'projects/shop/lessons/a.md', title: '쿠폰 버튼은 쓸 쿠폰이 없으면 회색이다', kw: 'a', day: '2026-10-01', stale: true }
const tx = {
  on: '기억 켜짐', off: '기억 꺼짐', muted: '쉬는 중', none: '등록 안 된 폴더', count: '%s개', turn_on: '켜기', turn_off: '끄기', panel: '패널',
  name: '기억', all: '전체', here: '이 프로젝트', prompt: '요청 때 떠올리기', session: '떠오른 기억', session_none: '없음', search: '검색', search_ph: '', search_none: '못 찾음',
  results: '검색 결과', back: '목록으로', stale: '낡음 가능', state: '상태', hippo: '해마', idle: '쉬는 중', busy: '정리 중', queue: '대기 %s건', login: '로그인 필요', sleep: '밤 정리', never: '없음',
  hits: '적중', usage: '사용량', usage_v: '%s번, %s 토큰, 약 $%s',
  tok: '이번 세션 %s 토큰, 기억 몫 %s (%s%)', new_recall: '방금 떠오른 기억 +%s 토큰', tokens: '이번 세션 토큰', tok_total: '쓴 양', tok_total_v: '%s (%s + %s)', tok_mine: '그중 기억', tok_mine_v: '%s (%s%)',
  tok_map: '시작 지도', tok_recall: '떠오른 기억 토큰', tok_open: '연 기억', tok_again: '다시 쓴 기억', tok_ctx: '컨텍스트', tok_reuse: '캐시', tok_none: '아직 없음', hooks_old: '훅이 오래됨', app: '앱 열기', cmd: '패널 열기', fail: '실패',
}
const spend = { total: '412k', new: '380k', out: '32k', reuse: '9.1M', ctx: '182k', mine: '9.2k', map: '3.7k', recall: '685', open: '4.8k', again: '0', last: '118', share: 2.2 }
const base = { ok: true, enabled: true, slug: 'shop', muted: false, prompt: true, count: 12, shown: 1, last: memory, lang: 'ko', spend, tx }
const full = { ...base, items: [memory], hippo: { alive: false, queue: 2, login: true }, last_sleep: 0, hits: 21, usage: { runs: 3, cost: '1.20', tokens: '1.4M' }, hooks_missing: 0 }

const BAND = { plugin: 'brain-panel', component: 'AbovePrompt', props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows: 10, bodyColumns: 100, scroll: { offset: 0, bodyRows: 5 }, view: {} } } as any
const PANE = { plugin: 'brain-panel', component: 'Pane', requestId: 'brain-panel', props: { title: 'brain', isFocused: false, bodyColumns: 40, placement: 'dock', scroll: { offset: 0, bodyRows: 20 }, view: {} } } as any

/** 엔진 자리: panel.py 대신 정해진 답을 주고, 받은 인자를 calls 에 남긴다 */
const engine = (on: any, calls: string[][], hasBrain = true) => {
  let now = 0
  on('command.register', () => ({ value: { command: 'brain-panel' } }))
  on('session.start', (_: any, e: any) => ({ cwd: e.cwd }))
  on('session.cwd', () => ({ value: '/shop' }))
  on('session.id', () => ({ value: 's1' }))
  on('session.surfaces', () => ({ value: ['desktop'] }))
  on('clock.now', () => ({ value: (now += 10000) }))
  on('clock.after', () => ({ value: { cancel: () => {} } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('tool.call', () => ({ result: {} }))
  on('process.run', (_: any, e: any) => {
    const args = e.argv.slice(2)
    calls.push(args)
    if (!hasBrain) return { value: { exitCode: 2, stdout: '', stderr: 'no such file' } }
    const answer = args[0] === 'state' ? full : args[0] === 'set' ? { ...base, enabled: args[1] !== 'off' } : args[0] === 'search' ? { ok: true, items: [memory] }
      : args[0] === 'body' ? { ...memory, ok: true, text: '# 본문' } : base
    return { value: { exitCode: 0, stdout: JSON.stringify(answer) + '\n', stderr: '' } }
  })
}
const settle = async () => { for (let i = 0; i < 60; i++) await Promise.resolve() }

test('입력창 위 한 줄에 상태와 방금 떠오른 기억이 보이고, 끄기가 config 로 넘어간다', async ($, on) => {
  const calls: string[][] = []
  engine(on, calls)
  await $.session.start({ cwd: '/shop', surface: 'desktop', isInteractive: true })
  await settle()
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...BAND, surface })
    expect((await ui.find({ type: 'Text', text: /기억 켜짐 - shop 12개 - 이번 세션 412k 토큰, 기억 몫 9.2k \(2.2%\)/ })) !== undefined).toBe(true)
    expect((await ui.find({ type: 'Text', text: /방금 떠오른 기억 \+118 토큰: 쿠폰/ })) !== undefined).toBe(true)
    await ui.unmount()
  }
  const ui = await $.ui.mount({ ...BAND, surface: 'desktop' })
  await ui.press({ key: 'power' })
  await settle()
  expect(calls.some(c => c[0] === 'set' && c[1] === 'off')).toBe(true)
  expect((await ui.find({ type: 'Text', text: /기억 꺼짐/ })) !== undefined).toBe(true)
  await ui.unmount()
})

test('brain 이 없는 기기에서는 한 줄을 그리지 않는다', async ($, on) => {
  engine(on, [], false)
  await $.session.start({ cwd: '/shop', surface: 'desktop', isInteractive: true })
  await settle()
  const ui = await $.ui.mount({ ...BAND, surface: 'desktop' })
  expect(await ui.find({ type: 'Button', key: 'power' })).toBe(undefined)
  await ui.unmount()
})

test('패널: 떠오른 기억을 누르면 본문, 검색하면 결과가 나온다', async ($, on) => {
  const calls: string[][] = []
  engine(on, calls)
  await $.session.start({ cwd: '/shop', surface: 'desktop', isInteractive: true })
  await settle()
  const band = await $.ui.mount({ ...BAND, surface: 'desktop' })
  await band.press({ key: 'panel' })
  await settle()
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect((await ui.find({ type: 'Text', text: /로그인 필요/ })) !== undefined).toBe(true)
  expect((await ui.find({ type: 'Text', text: /412k \(380k \+ 32k\)/ })) !== undefined).toBe(true)
  expect(calls.some(c => c.includes('--on') && c.includes('desktop'))).toBe(true)
  await ui.press({ key: `home:${memory.rel}` })
  await settle()
  expect((await ui.find({ type: 'Markdown' })) !== undefined).toBe(true)
  await ui.press({ key: 'back' })
  await settle()
  await ui.input({ key: 'search', text: '쿠폰 버튼' })
  await settle()
  expect(calls.some(c => c[0] === 'search' && c[1] === '쿠폰 버튼')).toBe(true)
  expect((await ui.find({ type: 'Button', key: `results:${memory.rel}` })) !== undefined).toBe(true)
  await ui.unmount()
})
