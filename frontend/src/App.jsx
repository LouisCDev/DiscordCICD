import { useEffect, useState } from 'react'
import { api } from './api.js'
import Feed from './components/Feed.jsx'

export default function App() {
  const [state, setState] = useState({ loading: true })
  const [selected, setSelected] = useState('')

  useEffect(() => {
    async function load() {
      const { invite_url: inviteUrl } = await api('/config')
      try {
        const user = await api('/me')
        const guilds = await api('/guilds')
        setState({ user, guilds, inviteUrl })
        setSelected(guilds[0]?.id ?? '')
      } catch (e) {
        if (e.status !== 401) throw e
        setState({ inviteUrl })
      }
    }
    load().catch((e) => setState({ error: e.message }))
  }, [])

  const logout = async () => {
    await api('/auth/logout', { method: 'POST' })
    window.location.assign('/')
  }

  if (state.loading) return <main className="center">Loading…</main>
  if (state.error) return <main className="center error">{state.error}</main>

  if (!state.user) {
    const failed = new URLSearchParams(window.location.search).has('error')
    return (
      <main className="center">
        <h1>Join Watch</h1>
        <p>See who joins your Discord server, and how risky they look.</p>
        {failed && <p className="error">Sign-in failed. Please try again.</p>}
        <a className="button primary" href="/api/auth/login">
          Sign in with Discord
        </a>
      </main>
    )
  }

  const guild = state.guilds.find((g) => g.id === selected)

  return (
    <main>
      <header className="row">
        <h1>Join Watch</h1>
        {state.guilds.length > 0 && (
          <select value={selected} onChange={(e) => setSelected(e.target.value)} aria-label="Server">
            {state.guilds.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </select>
        )}
        <span className="spacer" />
        <a href={state.inviteUrl} target="_blank" rel="noreferrer">
          Add bot to a server
        </a>
        <span className="muted">{state.user.name}</span>
        <button onClick={logout}>Sign out</button>
      </header>

      {guild ? (
        <Feed key={guild.id} guild={guild} />
      ) : (
        <p>
          No servers found. You need the Manage Server permission in a server that has the bot. If
          you just added the bot, sign out and in again.
        </p>
      )}
    </main>
  )
}
