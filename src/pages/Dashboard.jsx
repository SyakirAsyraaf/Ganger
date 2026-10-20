import { useNavigate } from 'react-router-dom'
import Topbar from '../components/Topbar'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'

export default function Dashboard() {
  const nav = useNavigate()

  return (
    <>
      <Topbar
        tabs={[{ label: 'Overview', active: true }, { label: 'Logs' }, { label: 'Activity' }]}
        projectId="7e983b55-75e8-4e87-a1a1"
      />

      <div className="page-wrap">
        <div className="action-pills">
          <a className="action-pill" onClick={() => nav('/import')}><I.PlusIcon />New Migration</a>
          <a className="action-pill" onClick={() => nav('/reports')}><I.ReportIcon />View Reports</a>
          <a className="action-pill" onClick={() => nav('/projects')}><I.FolderIcon />Manage Projects</a>
        </div>

        <div className="stats-label-hint">
          <svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6"/></svg>
          Activity in the past 7 days
        </div>

        <div className="stats-strip">
          <div className="stat-item">
            <div className="stat-num">4 <svg className="stat-spark" viewBox="0 0 48 20" fill="none"><polyline points="0,15 10,12 20,14 30,8 40,10 48,5" stroke="currentColor" strokeWidth="1.5" fill="none"/></svg></div>
            <div className="stat-lbl">Migrations</div>
          </div>
          <div className="stat-item">
            <div className="stat-num">148 <svg className="stat-spark" viewBox="0 0 48 20" fill="none"><polyline points="0,18 10,14 20,10 30,12 40,6 48,8" stroke="currentColor" strokeWidth="1.5" fill="none"/></svg></div>
            <div className="stat-lbl">Files converted</div>
          </div>
          <div className="stat-item">
            <div className="stat-num">96% <svg className="stat-spark" viewBox="0 0 48 20" fill="none"><polyline points="0,10 10,8 20,12 30,6 40,4 48,2" stroke="currentColor" strokeWidth="1.5" fill="none"/></svg></div>
            <div className="stat-lbl">Avg quality score</div>
          </div>
          <div className="stat-item">
            <div className="stat-num">12.4K <svg className="stat-spark" viewBox="0 0 48 20" fill="none"><polyline points="0,14 10,10 20,12 30,8 40,10 48,6" stroke="currentColor" strokeWidth="1.5" fill="none"/></svg></div>
            <div className="stat-lbl">Lines of code</div>
          </div>
        </div>

        <div className="content-grid">
          <div>
            <div className="section-block">
              <div className="section-header">
                <div className="section-title"><I.FolderIcon />Recent migrations</div>
                <div className="section-actions">
                  <a className="section-link" onClick={() => nav('/import')}><I.PlusIcon />Create</a>
                  <a className="section-link" onClick={() => nav('/projects')}>View all</a>
                </div>
              </div>

              <div className="list-row" onClick={() => nav('/generation')}>
                <div className="list-row-left">Fitness Tracker Pro</div>
                <div className="list-row-right">
                  <StatusPill type="info">In progress</StatusPill>
                  <span>2 hours ago</span>
                </div>
              </div>
              <div className="list-row" onClick={() => nav('/generation')}>
                <div className="list-row-left">WeatherNow App</div>
                <div className="list-row-right">
                  <StatusPill type="success">Verified</StatusPill>
                  <span>Jan 12</span>
                </div>
              </div>
              <div className="list-row" onClick={() => nav('/generation')}>
                <div className="list-row-left">QuickNotes Android</div>
                <div className="list-row-right">
                  <StatusPill type="warn">Review</StatusPill>
                  <span>Jan 10</span>
                </div>
              </div>
            </div>
          </div>

          <div>
            <div className="section-block">
              <div className="section-header">
                <div className="section-title"><I.BoxIcon />Active projects</div>
                <a className="section-link" onClick={() => nav('/projects')}>View all</a>
              </div>
              <div className="mini-card-list">
                <div className="mini-card" onClick={() => nav('/generation')}>
                  <div className="mc-title">Fitness Tracker</div>
                  <div className="mc-sub">Kotlin → Swift</div>
                  <div className="mc-time">In progress</div>
                </div>
                <div className="mini-card green" onClick={() => nav('/generation')}>
                  <div className="mc-title">WeatherNow</div>
                  <div className="mc-sub">Full stack</div>
                  <div className="mc-time">Verified</div>
                </div>
                <div className="mini-card orange" onClick={() => nav('/generation')}>
                  <div className="mc-title">QuickNotes</div>
                  <div className="mc-sub">Frontend UI</div>
                  <div className="mc-time">Needs review</div>
                </div>
                <div className="mini-card blue" onClick={() => nav('/import')}>
                  <div className="mc-title">+ New Project</div>
                  <div className="mc-sub">Start migration</div>
                  <div className="mc-time">&nbsp;</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  )
}