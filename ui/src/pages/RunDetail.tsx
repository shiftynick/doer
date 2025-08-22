import React, { useEffect, useMemo, useRef, useState } from 'react'

type Event = { ts: number; type: string; [k: string]: any }
type Artifact = { path: string; size: number; mtime: number }

export const RunDetail: React.FC<{ apiBase: string; runId: string }> = ({ apiBase, runId }) => {
  const [events, setEvents] = useState<Event[]>([])
  const [error, setError] = useState<string | null>(null)
  const [artifacts, setArtifacts] = useState<Artifact[]>([])
  const bottomRef = useRef<HTMLDivElement>(null)

  const url = useMemo(() => `${apiBase}/api/runs/${runId}/events`, [apiBase, runId])

  useEffect(() => {
    const es = new EventSource(url)
    es.onmessage = (ev) => {
      try {
        const obj = JSON.parse(ev.data)
        setEvents((prev) => [...prev, obj])
      } catch {
        // ignore
      }
    }
    es.onerror = () => {
      setError('Stream error; attempting to reconnect…')
      // Let EventSource auto-reconnect
    }
    return () => es.close()
  }, [url])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [events.length])

  useEffect(() => {
    const load = async () => {
      try {
        const r = await fetch(`${apiBase}/api/runs/${runId}/artifacts`)
        if (!r.ok) return
        const j = await r.json()
        setArtifacts(j.files || [])
      } catch {
        // ignore
      }
    }
    load()
    const id = setInterval(load, 3000)
    return () => clearInterval(id)
  }, [apiBase, runId])

  return (
    <div style={{ display: 'grid', gap: 12 }}>
      <h3>Run {runId}</h3>
      {error && <div style={{ color: 'crimson' }}>{error}</div>}
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 12 }}>
        <div style={{ border: '1px solid #ddd', borderRadius: 8, padding: 8, maxHeight: '60vh', overflow: 'auto', fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace', fontSize: 13 }}>
          {events.map((e, i) => (
            <div key={i}>
              <span style={{ opacity: 0.7 }}>{new Date((e.ts || 0) * 1000).toISOString()}</span>
              {' '}
              <strong>{e.type}</strong>
              {' '}
              <span style={{ opacity: 0.8 }}>{JSON.stringify(e)}</span>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>
        <div>
          <div style={{ fontWeight: 600, marginBottom: 8 }}>Artifacts</div>
          <div style={{ border: '1px solid #eee', borderRadius: 8, maxHeight: '60vh', overflow: 'auto' }}>
            <table style={{ width: '100%', fontSize: 13 }}>
              <tbody>
                {artifacts.map(a => (
                  <tr key={a.path}>
                    <td style={{ padding: '4px 8px' }}>{a.path}</td>
                    <td style={{ padding: '4px 8px', textAlign: 'right', whiteSpace: 'nowrap' }}>{a.size} B</td>
                    <td style={{ padding: '4px 8px', textAlign: 'right' }}>
                      <a href={`${apiBase}/api/runs/${runId}/artifacts/${encodeURIComponent(a.path)}`} target='_blank' rel='noreferrer'>Download</a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}




