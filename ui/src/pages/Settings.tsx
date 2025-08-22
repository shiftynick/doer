import React, { useEffect, useState } from 'react'

type Config = {
  artifacts_dir: string
  allowed_dirs: string[]
  default_max_concurrency: number
  default_retry: number
  default_timeout_ms: number
  max_bytes_read_per_run?: number | null
  max_bytes_write_per_run?: number | null
}

export const Settings: React.FC<{ apiBase: string }> = ({ apiBase }) => {
  const [cfg, setCfg] = useState<Config | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const run = async () => {
      try {
        const r = await fetch(`${apiBase}/api/config`)
        const j = await r.json()
        setCfg(j)
      } catch (e:any) {
        setError(e.message)
      }
    }
    run()
  }, [apiBase])

  return (
    <div style={{ display: 'grid', gap: 8 }}>
      <h3>Settings</h3>
      {error && <div style={{ color: 'crimson' }}>{error}</div>}
      {!cfg && !error && <div>Loading…</div>}
      {cfg && (
        <div style={{ border: '1px solid #eee', borderRadius: 8, padding: 12 }}>
          <div><strong>Artifacts dir</strong>: {cfg.artifacts_dir}</div>
          <div><strong>Allowed dirs</strong>: {cfg.allowed_dirs.join(', ') || '(none)'}</div>
          <div><strong>Max concurrency</strong>: {cfg.default_max_concurrency}</div>
          <div><strong>Default retry</strong>: {cfg.default_retry}</div>
          <div><strong>Default timeout (ms)</strong>: {cfg.default_timeout_ms}</div>
          <div><strong>Max bytes read/run</strong>: {cfg.max_bytes_read_per_run ?? 'unlimited'}</div>
          <div><strong>Max bytes write/run</strong>: {cfg.max_bytes_write_per_run ?? 'unlimited'}</div>
        </div>
      )}
    </div>
  )
}


