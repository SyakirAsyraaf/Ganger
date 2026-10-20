export default function StatusPill({ type = 'neutral', children, dot = true }) {
  return (
    <span className={`status-pill status-${type}`}>
      {dot && <span className="dot"></span>}
      {children}
    </span>
  )
}