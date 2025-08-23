import React, { useState } from 'react';

export const Planner: React.FC<{ apiBase: string; onPlannedXml: (xml: string) => void }> = ({ apiBase, onPlannedXml }) => {
  const [task, setTask] = useState('Copy a file from examples/data/input.txt to examples/data/output.txt')
  const [xml, setXml] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [validation, setValidation] = useState<string[] | null>(null)

  const plan = async () => {
    setBusy(true)
    setError(null)
    setValidation(null)
    try {
      const res = await fetch(`${apiBase}/api/plan`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ task }) })
      if (!res.ok) {
        // Try to surface error details from API (FastAPI returns {detail})
        let detail: string | undefined
        try {
          const err = await res.json()
          detail = (err && err.detail) ? String(err.detail) : undefined
        } catch {}
        throw new Error(`${res.status} ${res.statusText}${detail ? ` - ${detail}` : ''}`)
      }
      const j = await res.json()
      const planned = j.xml || ''
      setXml(planned)
      if (!planned.trim()) {
        setError('Planner returned empty XML')
      }
    } catch (e:any) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const validate = async () => {
    setBusy(true)
    setError(null)
    setValidation(null)
    try {
      const res = await fetch(`${apiBase}/api/validate`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ xml }) })
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
      const j = await res.json()
      setValidation(j.issues || [])
    } catch (e:any) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div style={{ display: 'grid', gap: 12 }}>
      <h3>Planner</h3>
      <textarea value={task} onChange={e => setTask(e.target.value)} rows={4} placeholder='Describe the task…' />
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <button onClick={plan} disabled={busy}>Plan</button>
        <button onClick={validate} disabled={busy || !xml}>Validate</button>
        <button onClick={() => onPlannedXml(xml)} disabled={!xml}>Use in New Run</button>
        {busy && <span>Working…</span>}
      </div>
      <textarea value={xml} onChange={e => setXml(e.target.value)} rows={16} style={{ width: '100%', fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace' }} placeholder='Planned XML will appear here…' />
      {error && <div style={{ color: 'crimson' }}>{error}</div>}
      {validation && (
        <div style={{ border: '1px solid #ddd', borderRadius: 8, padding: 8 }}>
          <div style={{ fontWeight: 600 }}>Validation</div>
          {validation.length === 0 ? (
            <div style={{ color: 'green' }}>No issues found.</div>
          ) : (
            <ul>
              {validation.map((v, i) => (
                <li key={i} style={{ color: 'crimson' }}>{v}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}


