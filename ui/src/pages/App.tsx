import React, { useMemo, useState } from 'react'
import { Dashboard } from './Dashboard'
import { NewRun } from './NewRun'
import { RunDetail } from './RunDetail'
import { Planner } from './Planner'
import { Settings } from './Settings'

export const App: React.FC = () => {
  const [route, setRoute] = useState<
    { name: 'dashboard' } |
    { name: 'newrun' } |
    { name: 'planner' } |
    { name: 'settings' } |
    { name: 'rundetail'; runId: string }
  >({ name: 'dashboard' })

  const apiBase = useMemo(() => import.meta.env.VITE_API_BASE || 'http://localhost:8000', [])

  const [newRunXml, setNewRunXml] = useState<string | undefined>(undefined)

  return (
    <div style={{ fontFamily: 'Inter, ui-sans-serif, system-ui, -apple-system', padding: 16, color: '#111', lineHeight: 1.4 }}>
      <header style={{ display: 'flex', gap: 12, alignItems: 'center', marginBottom: 16, borderBottom: '1px solid #eee', paddingBottom: 8 }}>
        <h2 style={{ margin: 0, cursor: 'pointer' }} onClick={() => setRoute({ name: 'dashboard' })}>Doer</h2>
        <nav style={{ display: 'flex', gap: 8 }}>
          <button onClick={() => setRoute({ name: 'dashboard' })}>Dashboard</button>
          <button onClick={() => setRoute({ name: 'planner' })}>Planner</button>
          <button onClick={() => setRoute({ name: 'newrun' })}>New Run</button>
          <button onClick={() => setRoute({ name: 'settings' })}>Settings</button>
        </nav>
      </header>
      {route.name === 'dashboard' && <Dashboard apiBase={apiBase} onOpen={(id) => setRoute({ name: 'rundetail', runId: id })} />}
      {route.name === 'newrun' && <NewRun apiBase={apiBase} initialXml={newRunXml} onStarted={(id) => setRoute({ name: 'rundetail', runId: id })} />}
      {route.name === 'planner' && <Planner apiBase={apiBase} onPlannedXml={(xml) => { setNewRunXml(xml); setRoute({ name: 'newrun' }) }} />}
      {route.name === 'settings' && <Settings apiBase={apiBase} />}
      {route.name === 'rundetail' && <RunDetail apiBase={apiBase} runId={route.runId} />}
    </div>
  )
}




