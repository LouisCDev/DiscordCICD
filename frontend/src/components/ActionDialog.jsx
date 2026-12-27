import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'

const DURATIONS = [
  [10, '10 minutes'],
  [60, '1 hour'],
  [1440, '1 day'],
  [10080, '1 week'],
]

export default function ActionDialog({ guildId, event, action, onDone, onClose }) {
  const dialog = useRef(null)
  const [reason, setReason] = useState('')
  const [minutes, setMinutes] = useState(60)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!dialog.current.open) dialog.current.showModal()
  }, [])

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const updated = await api(`/guilds/${guildId}/events/${event.event_id}/actions`, {
        method: 'POST',
        body: { action, reason, duration_minutes: minutes },
      })
      onDone(updated)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <dialog ref={dialog} onClose={onClose}>
      <form onSubmit={submit}>
        <h2>
          {action} {event.display_name}?
        </h2>
        <p className="muted">
          @{event.username} · {event.user_id}
        </p>
        {action === 'timeout' && (
          <label>
            Duration
            <select value={minutes} onChange={(e) => setMinutes(Number(e.target.value))}>
              {DURATIONS.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        )}
        <label>
          Reason (saved to the Discord audit log)
          <input value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} />
        </label>
        {error && <p className="error">{error}</p>}
        <div className="row end">
          <button type="button" onClick={onClose} disabled={busy}>
            Cancel
          </button>
          <button type="submit" className="danger" disabled={busy}>
            {busy ? 'Working…' : `Confirm ${action}`}
          </button>
        </div>
      </form>
    </dialog>
  )
}
