// brain 패널 - 입력창 위 한 줄과 옆 패널. 값과 문구는 전부 scripts/panel.py 가 준다(여기에는 화면 배치만 둔다)
import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { BrainState, Memory, View } from '../types'

const PANE = 'brain-panel'
const HOME: View = { kind: 'home' }

const state = atom({ plugin: 'brain-panel', key: 'state' } as const, null, { shape: 'state-1' })
const view = atom({ plugin: 'brain-panel', key: 'view' } as const, HOME, { shape: 'view-1' })
const results = atom({ plugin: 'brain-panel', key: 'results' } as const, [], { shape: 'results-1' })
const isOpen = atom({ plugin: 'brain-panel', key: 'isOpen' } as const, false)

/** `%s` 자리를 차례로 채운다 */
const fill = (text: string, ...args: (string | number)[]) =>
  args.reduce<string>((s, a) => s.replace('%s', String(a)), text)

let python = ''
let lastRun = 0
let isRunning = false
let isWaiting = false

/** panel.py 를 부른다. 못 부르면 null - brain 이 없는 기기에서는 아무것도 그리지 않는다 */
const ask = async ($: EngineInterface, args: string[]): Promise<any> => {
  const script = `${$.plugin.root}/../../scripts/panel.py`
  const where = ['--cwd', await $.session.cwd(), '--sid', await $.session.id(), '--on', (await $.session.surfaces()).join(',')]
  for (const py of python ? [python] : ['python3', 'python', 'py']) {
    try {
      const ran = await $.process.run([py, script, ...args, ...where], { timeoutMs: 20000 })
      if (ran.exitCode === 0 && ran.stdout.trim().startsWith('{')) {
        python = py
        return JSON.parse(ran.stdout)
      }
    } catch {
      // 이 이름의 파이썬이 없다 - 다음 이름으로
    }
  }
  return null
}

/** 상태를 다시 읽는다. 패널이 열려 있을 때만 해마, 적중률까지 읽는다 */
const refresh = async ($: EngineInterface, force = false) => {
  const now = await $.clock.now()
  if (isRunning || (!force && now - lastRun < 3000)) {
    // 연달아 떠오른 기억의 마지막 것도 보이게 한 번만 뒤로 미룬다
    if (!isWaiting) {
      isWaiting = true
      $.clock.after(3000, () => {
        isWaiting = false
        void refresh($, true)
      })
    }
    return
  }
  isRunning = true
  lastRun = now
  try {
    const got: BrainState | null = await ask($, [(await read($, isOpen)) ? 'state' : 'line'])
    await update($, state, was => (got && !got.items && was?.items ? { ...was, ...got } : got))
  } finally {
    isRunning = false
  }
}

const change = async ($: EngineInterface, args: string[]) => {
  const got: BrainState | null = await ask($, ['set', ...args])
  if (got?.ok) await update($, state, was => ({ ...was, ...got }))
  else $.ui.toast((await read($, state))?.tx.fail ?? 'brain')
}

const open = async ($: EngineInterface) => {
  await update($, isOpen, () => true)
  await $.ui.open({ id: PANE, title: 'brain' })
  await refresh($, true)
}

const show = async ($: EngineInterface, memory: Memory, from: 'home' | 'results') => {
  const got = await ask($, ['body', memory.rel])
  if (got?.ok) await update($, view, () => ({ kind: 'body', memory, text: String(got.text), from }) as View)
}

const search = async ($: EngineInterface, query: string) => {
  if (!query.trim()) return
  const got = await ask($, ['search', query.trim()])
  const items: Memory[] = got?.items ?? []
  await update($, results, () => items)
  await update($, view, () => ({ kind: 'results', query: query.trim(), items }) as View)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'brain-panel', description: 'brain 기억 패널 열기 (open the memory panel)' })
    const started = await next(e)
    void refresh($, true)
    return started
  })

  on('command.run', { command: 'brain-panel' }, async $ => {
    await open($)
    return { text: (await read($, state))?.tx.cmd ?? 'brain' }
  })

  // 앱이나 휴대폰이 세션에 붙는 순간에도 새 값을 보여 준다
  on('session.attach', async ($, e, next) => {
    const attached = await next(e)
    void refresh($, true)
    return attached
  })

  on('prompt.submit', async ($, e, next) => {
    const sent = await next(e)
    void refresh($, true)
    return sent
  })

  on('tool.call', async ($, e, next) => {
    const ran = await next(e)
    void refresh($)
    return ran
  })

  on('turn.complete', async ($, e, next) => {
    const done = await next(e)
    void refresh($, true)
    return done
  })

  on('ui.close', async ($, e, next) => {
    const closed = await next(e)
    if (e.id === PANE) {
      await update($, isOpen, () => false)
      await update($, view, () => HOME)
    }
    return closed
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const s = await read($, state)
    if (e.props.hasSurvey || !s) return next(e)
    const { Box, Button, Text } = $.ui.resolve(e)
    const t = s.tx
    const isResting = s.enabled && s.muted
    const parts = [s.enabled ? t.on : t.off]
    if (isResting) parts.push(t.muted)
    else if (s.enabled) parts.push(s.slug ? `${s.slug} ${fill(t.count, s.count)}` : t.none)
    if (s.spend) parts.push(fill(t.tok, s.spend.total, s.spend.mine, s.spend.share))

    return (
      <Box gap="sm" justifyContent="space-between">
        <Box flexDirection="column" flexShrink={1}>
          <Text wrap="end">{parts.join(' - ')}</Text>
          {s.enabled && !isResting && s.last && (
            <Text dimColor wrap="end">
              {s.spend && s.spend.last !== '0' ? fill(t.new_recall, s.spend.last) : t.session}: {s.last.title}
            </Text>
          )}
        </Box>
        <Box gap="sm" flexShrink={0}>
          {isResting ? (
            <Button key="wake" label={t.turn_on} onPress={() => change($, ['unmute'])} />
          ) : (
            <Button key="power" label={s.enabled ? t.turn_off : t.turn_on} onPress={() => change($, [s.enabled ? 'off' : 'on'])} />
          )}
          <Button key="panel" label={t.panel} onPress={() => open($)} />
        </Box>
      </Box>
    )
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Button, Input, Markdown, Text } = $.ui.resolve(e)
    const s = await read($, state)
    if (!s) return <Text dimColor>brain</Text>
    const t = s.tx
    const v = await read($, view)

    const row = (m: Memory, from: 'home' | 'results') => (
      <Button key={`${from}:${m.rel}`} plain onPress={() => show($, m, from)}>
        {m.title} <Text dimColor>{[m.day, m.stale ? t.stale : ''].filter(Boolean).join(', ')}</Text>
      </Button>
    )
    const toggle = (key: string, label: string, isOn: boolean, args: string[]) => (
      <Box justifyContent="space-between" gap="sm">
        <Text>{label}</Text>
        <Button key={key} label={isOn ? t.turn_off : t.turn_on} onPress={() => change($, args)} />
      </Box>
    )
    const fact = (label: string, value: string) => (
      <Box justifyContent="space-between" gap="sm">
        <Text dimColor>{label}</Text>
        <Text>{value}</Text>
      </Box>
    )

    if (v.kind === 'body') {
      const found = await read($, results)
      return (
        <Box flexDirection="column" gap="sm">
          <Button key="back" label={t.back} onPress={() => update($, view, () => (v.from === 'results' ? ({ kind: 'results', query: '', items: found } as View) : HOME))} />
          {v.memory.stale && <Text color="warning">{t.stale}</Text>}
          <Markdown text={v.text} />
          <Text dimColor>{v.memory.rel}</Text>
        </Box>
      )
    }

    const find = <Input key="search" label={t.search} placeholder={t.search_ph} onSubmit={value => search($, value)} />
    if (v.kind === 'results') {
      return (
        <Box flexDirection="column" gap="sm">
          {find}
          <Box justifyContent="space-between" gap="sm">
            <Text weight="semibold">{v.query ? `${t.results}: ${v.query}` : t.results}</Text>
            <Button key="back" label={t.back} onPress={() => update($, view, () => HOME)} />
          </Box>
          {v.items.length === 0 && <Text dimColor>{t.search_none}</Text>}
          {v.items.map(m => row(m, 'results'))}
        </Box>
      )
    }

    const worker = s.hippo
    const items = s.items ?? []
    const sleep = s.last_sleep ? new Date(s.last_sleep * 1000).toLocaleString(s.lang) : t.never
    return (
      <Box flexDirection="column" gap="md">
        <Box flexDirection="column" gap="xs">
          {toggle('all', `${t.name} - ${t.all}`, s.enabled, [s.enabled ? 'off' : 'on'])}
          {s.slug !== '' && toggle('here', `${t.here} - ${s.slug} ${fill(t.count, s.count)}`, !s.muted, [s.muted ? 'unmute' : 'mute'])}
          {toggle('prompt', t.prompt, s.prompt, ['prompt', s.prompt ? 'off' : 'on'])}
        </Box>
        {(s.hooks_missing ?? 0) > 0 && <Text color="warning">{t.hooks_old}</Text>}
        {worker?.login && <Text color="warning">{t.login}</Text>}
        {find}
        <Box flexDirection="column" gap="xs">
          <Text weight="semibold">{t.tokens}</Text>
          {!s.spend && <Text dimColor>{t.tok_none}</Text>}
          {s.spend && fact(t.tok_total, fill(t.tok_total_v, s.spend.total, s.spend.new, s.spend.out))}
          {s.spend && fact(t.tok_mine, fill(t.tok_mine_v, s.spend.mine, s.spend.share))}
          {s.spend && fact(`- ${t.tok_map}`, s.spend.map)}
          {s.spend && fact(`- ${t.tok_recall}`, s.spend.recall)}
          {s.spend && fact(`- ${t.tok_open}`, s.spend.open)}
          {s.spend && s.spend.again !== '0' && fact(`- ${t.tok_again}`, s.spend.again)}
          {s.spend && fact(t.tok_ctx, s.spend.ctx)}
          {s.spend && fact(t.tok_reuse, s.spend.reuse)}
        </Box>
        <Box flexDirection="column" gap="xs">
          <Text weight="semibold">{t.session}</Text>
          {items.length === 0 && <Text dimColor>{t.session_none}</Text>}
          {items.map(m => row(m, 'home'))}
        </Box>
        <Box flexDirection="column" gap="xs">
          <Text weight="semibold">{t.state}</Text>
          {worker && fact(t.hippo, [worker.alive ? t.busy : t.idle, worker.queue ? fill(t.queue, worker.queue) : ''].filter(Boolean).join(', '))}
          {fact(t.sleep, sleep)}
          {s.hits != null && fact(t.hits, `${s.hits}%`)}
          {s.usage && fact(t.usage, fill(t.usage_v, s.usage.runs, s.usage.tokens, s.usage.cost))}
        </Box>
        <Button key="app" label={t.app} onPress={() => void ask($, ['app'])} />
      </Box>
    )
  })
}
