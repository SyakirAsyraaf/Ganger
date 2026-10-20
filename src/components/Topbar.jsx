export default function Topbar({ title, actions, tabs, projectId }) {
  return (
    <header className="topbar">
      <div className="topbar-left">
        {tabs ? (
          <div className="topbar-tabs">
            {tabs.map((t, i) => (
              <div key={i} className={`topbar-tab ${t.active ? 'active' : ''}`}>{t.label}</div>
            ))}
          </div>
        ) : (
          <div className="page-title">{title}</div>
        )}
      </div>
      <div className="topbar-right">
        {projectId && <div className="topbar-id">Project ID <strong>{projectId}</strong></div>}
        {actions}
      </div>
    </header>
  )
}