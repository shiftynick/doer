import React, { useEffect, useState } from 'react'

type RunSummary = {
  run_id: string
  name?: string | null
  status: string
  started_at?: number | null
  ended_at?: number | null
  num_events: number
}

export const Dashboard: React.FC<{ apiBase: string; onOpen: (runId: string) => void }> = ({ apiBase, onOpen }) => {
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    const load = async () => {
      setLoading(true)
      try {
        const r = await fetch(`${apiBase}/api/runs`)
        const j = await r.json()
        if (!cancelled) setRuns(j.runs || [])
      } catch (e) {
        // ignore
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    const id = setInterval(load, 2500)
    return () => { cancelled = true; clearInterval(id) }
  }, [apiBase])

  return (
    <div>
      <h3>Recent Runs</h3>
      {loading && <div>Loading…</div>}
      <div style={{ display: 'grid', gap: 8 }}>
        {runs.map(r => (
          <div key={r.run_id} style={{ border: '1px solid #eee', borderRadius: 8, padding: 8, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <div style={{ fontWeight: 600 }}>{r.name || r.run_id}</div>
              <div style={{ opacity: 0.7, fontSize: 12 }}>events {r.num_events}</div>
            </div>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <span style={{ padding: '2px 8px', borderRadius: 999, fontSize: 12, background: r.status === 'ok' ? '#e6ffed' : r.status === 'error' ? '#ffe6e6' : '#eef2ff', color: '#333' }}>{r.status}</span>
              <button onClick={() => onOpen(r.run_id)}>Open</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}




