/** 기억 하나 (scripts/panel.py row) */
export type Memory = { rel: string; title: string; kw: string; day: string; stale: boolean }

/** 화면 문구 (scripts/cli_i18n.py 의 pn.*) */
export type Texts = Record<
  | 'name'
  | 'on'
  | 'off'
  | 'muted'
  | 'none'
  | 'count'
  | 'turn_on'
  | 'turn_off'
  | 'panel'
  | 'all'
  | 'here'
  | 'prompt'
  | 'session'
  | 'session_none'
  | 'search'
  | 'search_ph'
  | 'search_none'
  | 'results'
  | 'back'
  | 'stale'
  | 'state'
  | 'hippo'
  | 'idle'
  | 'busy'
  | 'queue'
  | 'login'
  | 'sleep'
  | 'never'
  | 'hits'
  | 'usage'
  | 'usage_v'
  | 'tok'
  | 'new_recall'
  | 'tokens'
  | 'tok_total'
  | 'tok_total_v'
  | 'tok_mine'
  | 'tok_mine_v'
  | 'tok_map'
  | 'tok_recall'
  | 'tok_open'
  | 'tok_again'
  | 'tok_ctx'
  | 'tok_reuse'
  | 'tok_none'
  | 'hooks_old'
  | 'app'
  | 'fail'
  | 'cmd'
  , string>

/** 이 세션의 토큰 (scripts/spend.py). 값은 5.2k 처럼 줄인 글이고 share 만 퍼센트 숫자다 */
export type Spend = Record<'total' | 'new' | 'out' | 'reuse' | 'ctx' | 'mine' | 'map' | 'recall' | 'open' | 'again' | 'last', string> & { share: number }

/** panel.py line 과 state 의 답. items 부터는 state 에만 있다 */
export type BrainState = {
  ok: boolean
  enabled: boolean
  slug: string
  muted: boolean
  prompt: boolean
  count: number
  shown: number
  last: Memory | null
  spend: Spend | null
  lang: string
  tx: Texts
  items?: Memory[]
  hippo?: { alive: boolean; queue: number; login: boolean }
  last_sleep?: number
  hits?: number | null
  usage?: { runs: number; cost: string; tokens: string }
  hooks_missing?: number
}

/** 패널이 지금 보여 주는 것 */
export type View =
  | { kind: 'home' }
  | { kind: 'results'; query: string; items: Memory[] }
  | { kind: 'body'; memory: Memory; text: string; from: 'home' | 'results' }

declare module 'claude-code' {
  interface PluginState {
    'brain-panel': {
      state: Shaped<BrainState | null>
      view: Shaped<View>
      results: Shaped<Memory[]>
      isOpen: boolean
    }
  }
}
