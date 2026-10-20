export default function Panel({ title, actions, children, headStyle, noPad }) {
  return (
    <div className="panel">
      {title && (
        <div className="panel-head" style={headStyle}>
          <h3>{title}</h3>
          {actions}
        </div>
      )}
      <div className={`panel-body ${noPad ? 'no-pad' : ''}`}>{children}</div>
    </div>
  )
}