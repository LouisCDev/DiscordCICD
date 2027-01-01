import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import { mergeEvents } from './events.js'

const PAGE_SIZE = 50
const REFRESH_MS = 30_000 // picks up actions taken by other moderators

/** History plus live updates for one server. */
export function useJoinFeed(guildId, onJoin) {
  const [events, setEvents] = useState([])
  const [status, setStatus] = useState('connecting')
  const [error, setError] = useState('')
  const [hasMore, setHasMore] = useState(false)
  const known = useRef(new Set())
  const notify = useRef(onJoin)
  notify.current = onJoin

  const add = useCallback((incoming) => {
    for (const event of incoming) known.current.add(event.event_id)
    setEvents((current) => mergeEvents(current, incoming))
  }, [])

  useEffect(() => {
    let cancelled = false
    let source
    let retry
    known.current = new Set()
    setEvents([])
    setError('')
    setStatus('connecting')

    const load = () => api(`/guilds/${guildId}/events`)
    // An expired session would otherwise reconnect forever: send the user back to sign in
    const signedOut = () => api('/me').then(() => false, (e) => e.status === 401)

    const connect = () => {
      source = new EventSource(`/api/guilds/${guildId}/stream`)
      source.onopen = () => setStatus('live')
      source.addEventListener('join', (message) => {
        const event = JSON.parse(message.data)
        if (!known.current.has(event.event_id)) notify.current(event)
        add([event])
      })
      source.onerror = () => {
        setStatus('reconnecting')
        // The browser gives up on HTTP errors, so retry ourselves
        if (source.readyState === EventSource.CLOSED) {
          signedOut().then((out) => {
            if (cancelled) return
            if (out) window.location.assign('/')
            else retry = setTimeout(connect, 5000)
          })
        }
      }
    }

    load()
      .then((history) => {
        if (cancelled) return
        add(history)
        setHasMore(history.length === PAGE_SIZE)
        connect()
      })
      .catch((e) => !cancelled && setError(e.message))

    const refresh = setInterval(() => {
      load()
        .then((latest) => !cancelled && add(latest))
        .catch((e) => {
          if (cancelled) return
          if (e.status === 401) window.location.assign('/')
          else setError(e.message)
        })
    }, REFRESH_MS)

    return () => {
      cancelled = true
      clearInterval(refresh)
      clearTimeout(retry)
      source?.close()
    }
  }, [guildId, add])

  const loadMore = async () => {
    const oldest = events.at(-1)
    if (!oldest) return
    try {
      const older = await api(`/guilds/${guildId}/events?before=${oldest.event_id}`)
      add(older)
      setHasMore(older.length === PAGE_SIZE)
    } catch (e) {
      setError(e.message)
    }
  }

  const replace = (event) => add([event])

  return { events, status, error, hasMore, loadMore, replace }
}
