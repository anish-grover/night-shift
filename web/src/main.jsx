import '@fontsource-variable/ibm-plex-sans'
import '@fontsource/ibm-plex-sans-condensed/400.css'
import '@fontsource/ibm-plex-sans-condensed/500.css'
import './base.css'
import './app.css'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Command } from 'cmdk'
import { ChartColumn, Column, Email, Gear, Home, MenuIcon, MoonIcon, Portfolio, Search, Sun, SunMoon, Task, UserMultiple } from './icons'
import { AnimatePresence, motion, MotionConfig } from 'motion/react'
import { lazy, Suspense, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router'
import { Toaster } from 'sonner'
import { act, DEMO, NAMES, plural, useAct, useData } from './data'
import { AddJob } from './add-job'
import Desk from './pages/desk'
import { Jobs, People } from './pages/finds'
import Tracker from './pages/tracker'
import { Agents, Settings } from './pages/crew'
import Today from './pages/today'
import { cx, EASE, Empty, Item, Menu, Modal, Moon, Note, Wait } from './ui'

const Story = lazy(() => import('./story/story')), Reports = lazy(() => import('./pages/reports'))
const PAGES = [['/today', 'Today', Home], ['/desk', 'Desk', Email], ['/jobs', 'Jobs', Portfolio], ['/people', 'People', UserMultiple], ['/tracker', 'Tracker', Column], ['/agents', 'Agents', Task], ['/reports', 'Reports', ChartColumn]]
const ALL = [...PAGES, ['/settings', 'Settings', Gear], ['/night', 'How it works', MoonIcon]]
const OLD = { '/apply': '/desk', '/pipeline': '/tracker', '/insights': '/reports', '/briefs': '/reports?show=briefs' }

/** Night unless you choose day, or to follow the clock. */
function useTheme() {
  const [pick, setPick] = useState(() => { if (!localStorage.dark) { localStorage.dark = 1; if (localStorage.look === 'auto') return 'night' } return localStorage.look || 'night' }), [h, setH] = useState(() => new Date().getHours())
  useEffect(() => { const t = setInterval(() => setH(new Date().getHours()), 60000); return () => clearInterval(t) }, [])
  const night = pick === 'auto' ? h >= 19 || h < 6 : pick === 'night'
  useEffect(() => { document.documentElement.dataset.theme = night ? 'night' : 'day'; localStorage.look = pick }, [night, pick])
  return { night, pick, setPick }
}

function Palette({ open, setOpen, addJob }) {
  const go = useNavigate(), run = useAct(), { data: jobs = [] } = useData('jobs'), { data: queue = [] } = useData('queue')
  const pick = f => () => { setOpen(false); f() }
  return (
    <Modal open={open} close={() => setOpen(false)} title={<span className="sr">Search and commands</span>} wide>
      <Command label="Search and commands" className="palette">
        <div className="palette-in"><Search size={17} aria-hidden="true" /><Command.Input autoFocus placeholder="Go to a page, find a job, start an agent" /></div>
        <Command.List>
          <Command.Empty>Nothing matches that.</Command.Empty>
          <Command.Group heading="Go to">{ALL.map(([to, name, I]) => <Command.Item key={to} onSelect={pick(() => go(to))}><I size={16} aria-hidden="true" />{name}</Command.Item>)}</Command.Group>
          <Command.Group heading="Do"><Command.Item onSelect={pick(addJob)}>Add a job by link</Command.Item>{Object.entries(NAMES).map(([k, v]) => <Command.Item key={k} value={`run ${v}`} onSelect={pick(() => run({ do: 'run', agent: k }))}>Run {v} now</Command.Item>)}</Command.Group>
          <Command.Group heading="On your desk">{queue.slice(0, 40).map(q => <Command.Item key={q.id} value={`desk ${q.title} ${q.id}`} onSelect={pick(() => go(`/desk?id=${q.id}`))}><span>{q.title}</span></Command.Item>)}</Command.Group>
          <Command.Group heading="Jobs">{jobs.filter(j => j.status !== 'closed').slice(0, 60).map(j => <Command.Item key={j.id} value={`job ${j.title} ${j.company} ${j.id}`} onSelect={pick(() => go(`/jobs?id=${j.id}`))}><span>{j.title}</span><small>{j.company}</small></Command.Item>)}</Command.Group>
        </Command.List>
      </Command>
    </Modal>
  )
}

function Shell() {
  const { data: live, isError, refetch } = useData('live'), { pathname, search } = useLocation(), { night, pick, setPick } = useTheme()
  const [open, setOpen] = useState(false), [adding, setAdding] = useState(false)
  const waiting = Object.values(live?.waiting || {}).reduce((a, b) => a + b, 0), busy = live?.agents.filter(a => a.running).length || 0
  useEffect(() => { scrollTo(0, 0); act({ do: 'visit' }).catch(() => {}); document.title = `${ALL.find(p => p[0] === pathname)?.[1] || 'Not found'} · Night Shift` }, [pathname])
  useEffect(() => { const key = e => { if ((e.metaKey || e.ctrlKey) && e.key === 'k') { e.preventDefault(); setOpen(o => !o) } }; addEventListener('keydown', key); return () => removeEventListener('keydown', key) }, [])
  if (OLD[pathname]) return <Navigate replace to={OLD[pathname].includes('?') ? OLD[pathname] : OLD[pathname] + search} />
  const LookIcon = pick === 'auto' ? SunMoon : night ? MoonIcon : Sun
  const link = ([to, name, I], phone) => { const at = pathname === to; return <Link key={to} to={to} aria-current={at ? 'page' : undefined}>{at && <motion.i layoutId={phone ? 'tab' : 'nav'} transition={{ duration: .4, ease: EASE }} />}{phone && <I size={19} aria-hidden="true" />}<span>{name}</span>{to === '/desk' && waiting > 0 && <b>{waiting}<span className="sr"> waiting</span></b>}</Link> }
  return (
    <div className="app">
      <a className="skip" href="#main">Skip to content</a>
      <header className="bar">
        <Link to="/today" className="brand"><Moon day={!night} /><span>Night Shift</span></Link>
        <nav aria-label="Main">{PAGES.map(p => link(p))}</nav>
        <div className="tools">
          <span className={cx('busy', busy && 'on')} title={busy ? `${plural(busy, 'agent')} working` : 'Agents are between runs'}><i className={busy ? 'pulse' : ''} />{busy ? `${busy} working` : 'Resting'}</span>
          <button className="icon" onClick={() => setOpen(true)} aria-label="Search and commands" title="Search (⌘K)"><Search size={17} /></button>
          <Menu trigger={<button className="icon" aria-label="Day or night look" title="Day or night look"><LookIcon size={17} /></button>}>{[['auto', 'Follow the clock', SunMoon], ['day', 'Day', Sun], ['night', 'Night', MoonIcon]].map(([k, n, I]) => <Item key={k} onSelect={() => setPick(k)}><I size={17} aria-hidden="true" />{n}{pick === k && <small>on</small>}</Item>)}</Menu>
          <Link className="icon" to="/settings" aria-label="Settings" title="Settings" aria-current={pathname === '/settings' ? 'page' : undefined}><Gear size={17} /></Link>
        </div>
      </header>
      <main id="main">
        {isError && <Empty title="The agents are not answering." text="In Terminal, run: run.py service on" label="Try again" onClick={refetch} />}
        {live?.sample && <Note>{DEMO ? <>Live demo with invented people and jobs. Nothing is sent, and changes last until you reload. <a className="link" href="https://github.com/anish-grover/night-shift#install">Get your own copy</a></> : 'Sample data. These people, companies and jobs are invented, and nothing here can send.'}</Note>}
        {!isError && <motion.div key={pathname} className="page" initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .4, ease: EASE }}><Suspense fallback={<Wait />}><Routes>
          <Route path="/today" element={<Today add={() => setAdding(true)} />} /><Route path="/desk" element={<Desk />} /><Route path="/jobs" element={<Jobs add={() => setAdding(true)} />} /><Route path="/people" element={<People />} />
          <Route path="/tracker" element={<Tracker />} /><Route path="/agents" element={<Agents />} /><Route path="/reports" element={<Reports />} /><Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Empty title="There is no page here." to="/today" label="Go to Today" />} />
        </Routes></Suspense></motion.div>}
      </main>
      <nav className="phone" aria-label="Main">{[PAGES[0], PAGES[1], PAGES[2], PAGES[4]].map(p => link(p, true))}
        <Menu trigger={<button aria-label="More pages"><MenuIcon size={20} /><span>More</span></button>}>{[PAGES[3], PAGES[5], PAGES[6], ...ALL.slice(7)].map(([to, n, I]) => <Item key={to} asChild><Link to={to}><I size={17} aria-hidden="true" />{n}</Link></Item>)}</Menu></nav>
      <Palette open={open} setOpen={setOpen} addJob={() => setAdding(true)} /><AddJob open={adding} close={() => setAdding(false)} />
      <Toaster position="bottom-right" toastOptions={{ unstyled: true, classNames: { toast: 'toast-app', actionButton: 'toast-act' } }} />
    </div>
  )
}

createRoot(document.getElementById('root')).render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 1000 } } })}>
    <MotionConfig reducedMotion="user"><BrowserRouter basename={import.meta.env.BASE_URL}><Routes><Route path="/" element={<Navigate replace to="/night" />} /><Route path="/night" element={<Suspense fallback={null}><Story /></Suspense>} /><Route path="*" element={<Shell />} /></Routes></BrowserRouter></MotionConfig>
  </QueryClientProvider>)
