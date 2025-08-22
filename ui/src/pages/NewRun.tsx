import React, { useState } from 'react'

export const NewRun: React.FC<{ apiBase: string; onStarted: (runId: string) => void; initialXml?: string }> = ({ apiBase, onStarted, initialXml }) => {
  const [xml, setXml] = useState(initialXml ?? `<flow version="1.0" name="sample_copy">
  <variables>
    <var name="input" value="examples/data/input.txt"/>
    <var name="output" value="examples/data/output.txt"/>
  </variables>
  <steps>
    <step id="r" name="read">
      <action>files.read</action>
      <params>
        <path>${'{'}input{'}'}</path>
      </params>
      <assign var="text" from="result.text"/>
    </step>
    <step id="w" name="write">
      <action>files.write</action>
      <params>
        <path>${'{'}output{'}'}</path>
        <text>${'{'}text{'}'}</text>
        <create_parents>true</create_parents>
      </params>
    </step>
  </steps>
</flow>`) // embedded with escaped template braces
  const [dry, setDry] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [validation, setValidation] = useState<string[] | null>(null)

  const start = async () => {
    setBusy(true)
    setError(null)
    setValidation(null)
    try {
      const res = await fetch(`${apiBase}/api/run`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ xml, dry_run: dry }) })
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
      const j = await res.json()
      onStarted(j.run_id)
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
      <h3>New Run</h3>
      <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <input type='checkbox' checked={dry} onChange={e => setDry(e.target.checked)} /> Dry-run
      </label>
      <textarea value={xml} onChange={e => setXml(e.target.value)} rows={16} style={{ width: '100%', fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace' }} />
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <button onClick={start} disabled={busy}>Start</button>
        <button onClick={validate} disabled={busy}>Validate</button>
        {busy && <span>Working…</span>}
      </div>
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




