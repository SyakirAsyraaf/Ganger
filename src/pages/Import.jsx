// src/pages/Import.jsx
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Topbar from '../components/Topbar'
import Stepper from '../components/Stepper'
import Panel from '../components/Panel'
import * as I from '../components/Icons'
import { fetchGitHubRepo } from '../services/migrationService'

export default function Import() {
  const nav = useNavigate()
  const [repoUrl, setRepoUrl] = useState("https://github.com/MindorksOpenSource/android-mvvm-architecture")
  const [loading, setLoading] = useState(false)
  const [fetchedData, setFetchedData] = useState(null)
  const [error, setError] = useState("")

  const handleFetchRepo = async () => {
    setLoading(true)
    setError("")
    try {
      console.log("📥 Fetching GitHub Repo...")
      const rawData = await fetchGitHubRepo(repoUrl)

      // Normalize backend fields to match your layout's expected keys
      const rawFiles = rawData.files || []
      const calculatedLoc = rawFiles.reduce((acc, f) => {
        const lines = f.content ? f.content.split('\n').length : 0
        return acc + lines
      }, 0)

      const normalized = {
        repo: rawData.repo || rawData.repo_name || repoUrl,
        branch: rawData.branch || rawData.default_branch || "main",
        total_files: rawData.total_files || rawFiles.length,
        total_loc: rawData.total_loc || calculatedLoc,
        files: rawFiles.map((file) => ({
          ...file,
          filename: file.filename || file.path || "unnamed_file",
          path: file.path || file.filename,
          type: file.type || (file.path ? file.path.split('.').pop() : 'file'),
          loc: file.loc || (file.content ? file.content.split('\n').length : 0)
        }))
      }

      setFetchedData(normalized)
      localStorage.setItem('ganger_repo_data', JSON.stringify(normalized))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleProceedToAnalysis = () => {
    if (!fetchedData) return
    localStorage.setItem('ganger_repo_data', JSON.stringify(fetchedData))
    nav('/analysis', {
      state: {
        repoName: fetchedData.repo,
        files: fetchedData.files,
        totalFiles: fetchedData.total_files,
        totalLoc: fetchedData.total_loc
      }
    })
  }

  return (
    <>
      <Topbar title="New Migration" actions={<button className="btn-sm btn-sm-secondary" onClick={() => nav('/')}>Cancel</button>} />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={0} />

      <div className="page-wrap">
        <div className="section-block">
          <Panel title="Repository URL" actions={<span style={{ fontSize: 11, color: '#737373' }}>Public Android projects only</span>}>
            <div className="url-field">
              <input
                type="text"
                className="url-input"
                value={repoUrl}
                onChange={(e) => setRepoUrl(e.target.value)}
                placeholder="https://github.com/username/repository"
              />
              <button className="btn-sm btn-sm-primary" onClick={handleFetchRepo} disabled={loading}>
                <I.SearchIcon />
                {loading ? 'Fetching Repo...' : 'Fetch'}
              </button>
            </div>
            {error && <div style={{ color: '#EF4444', fontSize: 12, marginTop: 8 }}>⚠️ {error}</div>}
          </Panel>
        </div>

        {fetchedData && (
          <div className="split-2">
            <Panel title={`Extracted Files (${fetchedData.files.length})`} noPad>
              <div className="file-tree-wrap">
                {fetchedData.files.map((file, idx) => (
                  <div className="tree-item" key={idx}>
                    <input type="checkbox" defaultChecked />
                    <I.FileIcon />
                    <span>{file.filename}</span>
                    <span className={`tree-tag tag-${file.type}`}>{file.type}</span>
                  </div>
                ))}
              </div>
            </Panel>

            <Panel title="Repository Info">
              <div className="meta-list">
                <div className="meta-item"><span className="mi-lbl">Repository</span><span className="mi-val">{fetchedData.repo}</span></div>
                <div className="meta-item"><span className="mi-lbl">Branch</span><span className="mi-val">{fetchedData.branch}</span></div>
                <div className="meta-item"><span className="mi-lbl">Extracted Files</span><span className="mi-val">{fetchedData.total_files}</span></div>
                <div className="meta-item"><span className="mi-lbl">Total LOC</span><span className="mi-val">{fetchedData.total_loc} lines</span></div>
              </div>
            </Panel>
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 20 }}>
          <button className="btn-sm btn-sm-secondary" onClick={() => nav('/')}>← Back</button>
          <button className="btn-sm btn-sm-primary" onClick={handleProceedToAnalysis} disabled={!fetchedData}>
            Continue to analysis →
          </button>
        </div>
      </div>
    </>
  )
}