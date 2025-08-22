export type RunsResponse = { runs: Array<{ run_id: string; name?: string | null; status: string; num_events: number }> }

export async function listRuns(apiBase: string): Promise<RunsResponse> {
  const r = await fetch(`${apiBase}/api/runs`)
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`)
  return r.json()
}




