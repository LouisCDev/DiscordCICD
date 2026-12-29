// Simulation only: replaces fetch and EventSource so the real panel runs with invented data.
// Nothing here talks to Discord, AWS or any other server.

const GUILD = { id: '100000000000000001', name: 'Demo Community', actions: ['kick', 'ban', 'timeout'] }

const HOUR = 3_600_000
const DAY = 24 * HOUR
const COLORS = ['#5865f2', '#3ba55d', '#e0a526', '#ed4245', '#eb459e', '#2d9cdb']

// Same signals and points as backend/app/risk.py
const SIGNALS = {
  day1: [50, 'Account is less than 1 day old'],
  day7: [35, 'Account is less than 7 days old'],
  day30: [20, 'Account is less than 30 days old'],
  spammer: [60, 'Discord has flagged this account as a likely spammer'],
  noAvatar: [15, 'Uses the default avatar'],
  link: [30, 'Name contains a link or invite'],
  scamWord: [20, 'Name contains a word often used by scammers'],
  digits: [10, 'Username contains a long run of digits'],
  burst: [25, 'Join burst: 6 joins within 60 seconds'],
}

// [username, display name, account age, signals]
const HISTORY = [
  ['maple_reads', 'Maple', 900 * DAY, []],
  ['pixel.otter', 'Pixel Otter', 400 * DAY, []],
  ['quiet_comet', 'Comet', 19 * DAY, ['day30']],
  ['free_nitro_48213', 'FREE NITRO', 5 * HOUR, ['day1', 'noAvatar', 'scamWord', 'digits']],
  ['sam_builds', 'Sam (higher role)', 1200 * DAY, []],
]

const INCOMING = [
  ['river_song', 'River', 640 * DAY, []],
  ['newhere_2027', 'New Here', 3 * DAY, ['day7', 'noAvatar']],
  ['support_team_90412', 'Discord Support', 9 * HOUR, ['day1', 'noAvatar', 'scamWord', 'digits']],
  ['lofi_lantern', 'Lantern', 75 * DAY, []],
  ['promo_drop', 'join discord.gg/example', 2 * DAY, ['day7', 'link']],
]

let counter = 0
const events = []
const streams = new Set()

function avatar(name, plain) {
  const color = plain ? '#747f8d' : COLORS[name.length % COLORS.length]
  const letter = plain ? '?' : name[0].toUpperCase()
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><rect width="48" height="48" fill="${color}"/><text x="24" y="32" font-family="sans-serif" font-size="22" fill="white" text-anchor="middle">${letter}</text></svg>`
  return `data:image/svg+xml,${encodeURIComponent(svg)}`
}

function makeEvent([username, displayName, age, signals], joinedAt = Date.now()) {
  counter += 1
  const hits = signals.map((key) => SIGNALS[key])
  const score = Math.min(100, hits.reduce((total, [points]) => total + points, 0))
  const userId = String(900000000000000000n + BigInt(counter))
  return {
    event_id: `${String(joinedAt).padStart(13, '0')}-${userId}`,
    user_id: userId,
    username,
    display_name: displayName,
    avatar_url: avatar(displayName, signals.includes('noAvatar')),
    is_bot: false,
    joined_at: new Date(joinedAt).toISOString(),
    account_created_at: new Date(joinedAt - age).toISOString(),
    risk_score: score,
    risk_level: score >= 60 ? 'high' : score >= 30 ? 'medium' : 'low',
    reasons: hits.map(([, reason]) => reason),
    actions: [],
  }
}

HISTORY.forEach((row, i) => events.push(makeEvent(row, Date.now() - (HISTORY.length - i) * 17 * 60_000)))

function emit(row) {
  const event = makeEvent(row)
  events.push(event)
  for (const stream of streams) stream.deliver(event)
}

let next = 0
export function simulateJoin() {
  emit(INCOMING[next++ % INCOMING.length])
}

export function simulateRaid() {
  for (let i = 0; i < 6; i++) {
    setTimeout(() => {
      const n = 10000 + counter * 37
      emit([`raider_${n}`, `raider ${i + 1}`, 4 * HOUR, ['day1', 'noAvatar', 'digits', 'burst']])
    }, i * 300)
  }
}

const json = (body, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }))

window.fetch = (url, options = {}) => {
  const path = String(url)
  if (path === '/api/config') return json({ invite_url: '#' })
  if (path === '/api/me') return json({ id: '1', name: 'Demo Moderator' })
  if (path === '/api/guilds') return json([GUILD])
  if (path === '/api/auth/logout') return new Promise(() => {}) // nothing to sign out of

  const action = path.match(/\/events\/([^/]+)\/actions$/)
  if (action && options.method === 'POST') {
    const event = events.find((e) => e.event_id === action[1])
    if (event.display_name.includes('higher role')) {
      return json({ detail: 'Their highest role is equal to or above yours' }, 403)
    }
    const { action: name, reason } = JSON.parse(options.body)
    event.actions = [
      ...event.actions,
      { action: name, reason, by_name: 'Demo Moderator', at: new Date().toISOString() },
    ]
    return json({ ...event })
  }

  if (path.includes('/events')) return json([...events].reverse())
  return json({ detail: 'Not found' }, 404)
}

window.EventSource = class {
  static CLOSED = 2
  readyState = 0
  listeners = []

  constructor() {
    streams.add(this)
    setTimeout(() => {
      this.readyState = 1
      this.onopen?.()
    }, 200)
  }

  addEventListener(_type, listener) {
    this.listeners.push(listener)
  }

  deliver(event) {
    for (const listener of this.listeners) listener({ data: JSON.stringify(event) })
  }

  close() {
    this.readyState = 2
    streams.delete(this)
  }
}
