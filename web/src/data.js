import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'

/** True only in the online demo, which has no server behind it. */
export const DEMO = import.meta.env.MODE === 'demo'
const sample = DEMO ? import('./sample.js') : null
export const resumeUrl = id => DEMO ? `${import.meta.env.BASE_URL}resumes/resume-${id}.pdf` : `/resume?id=${id}`

let token
async function get(path) {
  if (DEMO) return (await sample).read(path)
  const r = await fetch(`/api/${path}`)
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).message || 'The harness is not answering.')
  return r.json()
}

export async function act(body) {
  if (DEMO) return (await sample).change(body)
  token ??= (await get('session')).token
  const send = () => fetch('/api/do', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Token': token }, body: JSON.stringify(body) })
  let r = await send()
  if (r.status === 403) {            // the service restarted, so it has a new token
    token = (await get('session')).token
    r = await send()
  }
  return r.json()
}

const EVERY = { live: 3000, queue: 8000, jobs: 15000, people: 30000, pipeline: 20000, insights: 30000, briefs: 60000 }
export const useData = name => useQuery({ queryKey: [name], queryFn: () => get(name), refetchInterval: EVERY[name] || false })

export function useAct() {
  const qc = useQueryClient()
  return async (body, quiet) => {
    let r
    try { r = await act(body) } catch { r = { ok: false, message: 'The harness is not answering. Is the service on?' } }
    if (!quiet && r.message) (r.ok ? toast.success : toast.error)(r.message, r.ok && body.do === 'reject'
      ? { action: { label: 'Undo', onClick: async () => { await act({ do: 'restore', id: body.id }); qc.invalidateQueries() } } } : undefined)
    qc.invalidateQueries()
    return r
  }
}

export function useNow(ms = 1000) {
  const [now, set] = useState(Date.now() / 1000)
  useEffect(() => { const t = setInterval(() => set(Date.now() / 1000), ms); return () => clearInterval(t) }, [ms])
  return now
}

export function ago(t, now = Date.now() / 1000) {
  if (!t) return 'never'
  const m = Math.floor((now - t) / 60)
  return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.floor(m / 60)} h ago` : `${Math.floor(m / 1440)} d ago`
}
export const clock = t => new Date(t * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
export const plural = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`
export const safe = u => (/^https?:\/\//.test(u || '') ? u : undefined)

export const KINDS = { reply: 'Replies', application: 'Applications', founder: 'Founder emails', followup: 'Follow-ups', linkedin: 'LinkedIn notes' }
export const NAMES = {
  careers: 'Careers', webscout: 'Web scout', boards: 'Job alerts', linkedin: 'LinkedIn', founders: 'Founders', contacts: 'Contacts',
  matcher: 'Matcher', writer: 'Writer', forms: 'Forms', checker: 'Checker', inbox: 'Inbox', brief: 'Brief',
}
export const split = title => {      // "Role at Company"
  const i = title.lastIndexOf(' at ')
  return i < 0 ? [title, ''] : [title.slice(0, i), title.slice(i + 4)]
}

/** A run's error in plain words. The exact text stays in data/harness.log. */
export const plainly = note => /errno|gaierror|connection|timed? ?out|unreachable/i.test(note || '') ? 'Could not reach the internet. It will try again.' : note
