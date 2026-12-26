import { useState } from 'react'
import { useAct } from './data'
import { Modal } from './ui'

export function AddJob({ open, close }) {
  const run = useAct(), [f, set] = useState({}), [busy, setBusy] = useState(false)
  const field = (k, label, extra) => <label className="field">{label}<input value={f[k] || ''} onChange={e => set({ ...f, [k]: e.target.value })} {...extra} /></label>
  return (
    <Modal open={open} close={close} title="Add a job by link" text="The writer prepares a resume and a note for it next, whatever its fit.">
      <form className="stack" onSubmit={async e => { e.preventDefault(); setBusy(true); const r = await run({ do: 'addjob', ...f }); setBusy(false); if (r.ok) { set({}); close() } }}>
        {field('url', 'Link to the job', { type: 'url', required: true, placeholder: 'https://' })}
        <div className="pair">{field('title', 'Role', { required: true })}{field('company', 'Company')}</div>
        <label className="field">Job post, if the site blocks automated readers<textarea rows="5" value={f.description || ''} onChange={e => set({ ...f, description: e.target.value })} /></label>
        <div className="row end"><button type="button" className="btn plain" onClick={close}>Cancel</button><button className="btn dark" disabled={busy}>Add job</button></div>
      </form>
    </Modal>
  )
}
