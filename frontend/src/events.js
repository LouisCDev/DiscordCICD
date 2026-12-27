// Event ids start with a fixed-width timestamp, so string order is time order.
export function mergeEvents(current, incoming) {
  const byId = new Map(current.map((event) => [event.event_id, event]))
  for (const event of incoming) byId.set(event.event_id, event)
  return [...byId.values()].sort((a, b) => b.event_id.localeCompare(a.event_id))
}

export function accountAge(createdAt, joinedAt) {
  const hours = Math.floor((new Date(joinedAt) - new Date(createdAt)) / 3_600_000)
  if (hours < 24) return `${Math.max(hours, 0)} hours`
  const days = Math.floor(hours / 24)
  if (days < 60) return `${days} days`
  if (days < 730) return `${Math.floor(days / 30)} months`
  return `${Math.floor(days / 365)} years`
}
