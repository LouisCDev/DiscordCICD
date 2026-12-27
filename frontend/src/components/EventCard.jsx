import { accountAge } from '../events.js'

export default function EventCard({ event, actions, onAction }) {
  return (
    <li className={`card risk-${event.risk_level}`}>
      <img src={event.avatar_url} alt="" width="48" height="48" />
      <div className="details">
        <div className="row">
          <strong>{event.display_name}</strong>
          <span className="muted">@{event.username}</span>
          {event.is_bot && <span className="badge">BOT</span>}
          <span className={`badge ${event.risk_level}`}>
            {event.risk_level} risk · {event.risk_score}
          </span>
        </div>
        <p className="muted">
          Joined {new Date(event.joined_at).toLocaleString()} · account age{' '}
          {accountAge(event.account_created_at, event.joined_at)} · ID {event.user_id}
        </p>
        {event.reasons?.length > 0 && (
          <ul className="reasons">
            {event.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        )}
        {event.actions?.map((a) => (
          <p key={a.at} className="history">
            {a.action} by {a.by_name}
            {a.reason && `: ${a.reason}`}
          </p>
        ))}
      </div>
      <div className="row">
        {actions.map((action) => (
          <button key={action} onClick={() => onAction(event, action)}>
            {action}
          </button>
        ))}
      </div>
    </li>
  )
}
