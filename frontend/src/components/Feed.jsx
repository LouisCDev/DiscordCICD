import { useState } from 'react'
import { useJoinFeed } from '../useJoinFeed.js'
import ActionDialog from './ActionDialog.jsx'
import EventCard from './EventCard.jsx'

export default function Feed({ guild }) {
  const [filter, setFilter] = useState('all')
  const [pending, setPending] = useState(null)
  const [toast, setToast] = useState(null)

  const announce = (event) => {
    const text = `${event.display_name} joined ${guild.name} (${event.risk_level} risk)`
    setToast({ text, level: event.risk_level })
    setTimeout(() => setToast((t) => (t?.text === text ? null : t)), 6000)
    if (window.Notification?.permission === 'granted') {
      new Notification('New member', { body: text, tag: event.event_id })
    }
  }

  const { events, status, error, hasMore, loadMore, replace } = useJoinFeed(guild.id, announce)
  const visible = events.filter((e) => filter === 'all' || e.risk_level === filter)

  return (
    <section>
      <div className="row toolbar">
        <span className={`status ${status}`}>{status}</span>
        <select value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Risk filter">
          <option value="all">All risk levels</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
        {window.Notification?.permission === 'default' && (
          <button onClick={() => Notification.requestPermission()}>Enable desktop alerts</button>
        )}
      </div>

      {error && <p className="error">{error}</p>}
      {visible.length === 0 && <p className="muted">No joins to show yet.</p>}
      <ul className="events">
        {visible.map((event) => (
          <EventCard
            key={event.event_id}
            event={event}
            actions={guild.actions}
            onAction={(target, action) => setPending({ event: target, action })}
          />
        ))}
      </ul>
      {hasMore && <button onClick={loadMore}>Load older</button>}

      {pending && (
        <ActionDialog
          guildId={guild.id}
          {...pending}
          onClose={() => setPending(null)}
          onDone={(updated) => {
            replace(updated)
            setPending(null)
          }}
        />
      )}
      {toast && (
        <div className={`toast ${toast.level}`} role="status">
          {toast.text}
        </div>
      )}
    </section>
  )
}
