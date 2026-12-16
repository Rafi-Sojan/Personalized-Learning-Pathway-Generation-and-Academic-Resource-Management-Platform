import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from 'react'
import { BookOpen, BrainCircuit, ChevronRight, CircleUserRound, Compass, FileText, Home, Library, Menu, Route, Settings, ShieldCheck, X } from 'lucide-react'
import { BrowserRouter, Link, Navigate, Route as AppRoute, Routes, useLocation } from 'react-router-dom'
import { readStoredUser } from './services/auth'
const Dashboard = lazy(() => import('./pages/Dashboard').then((module) => ({ default: module.Dashboard })))
const Courses = lazy(() => import('./pages/Courses').then((module) => ({ default: module.Courses })))
const ConceptMap = lazy(() => import('./pages/ConceptMap').then((module) => ({ default: module.ConceptMap })))
const StudyRoadmap = lazy(() => import('./pages/StudyRoadmap').then((module) => ({ default: module.StudyRoadmap })))
const SyllabusSources = lazy(() => import('./pages/SyllabusSources').then((module) => ({ default: module.SyllabusSources })))
const Login = lazy(() => import('./pages/Login').then((module) => ({ default: module.Login })))
const Account = lazy(() => import('./pages/Account').then((module) => ({ default: module.Account })))
const Exams = lazy(() => import('./pages/Exams').then((module) => ({ default: module.Exams })))
const Admin = lazy(() => import('./pages/Admin').then((module) => ({ default: module.Admin })))
const RvceCatalog = lazy(() => import('./pages/RvceCatalog').then((module) => ({ default: module.RvceCatalog })))
import './styles.css'

type Page = 'dashboard' | 'courses' | 'concepts' | 'roadmap' | 'syllabus' | 'account' | 'exams' | 'admin' | 'rvce'
const navigation: { id: Page; label: string; icon: typeof Home }[] = [
  { id: 'dashboard', label: 'Dashboard', icon: Home }, { id: 'courses', label: 'My subjects', icon: BookOpen }, { id: 'rvce', label: 'RVCE syllabus', icon: BookOpen }, { id: 'syllabus', label: 'Syllabus copies', icon: Library }, { id: 'concepts', label: 'Concept map', icon: BrainCircuit }, { id: 'roadmap', label: 'Study roadmap', icon: Route }, { id: 'exams', label: 'Question frequency', icon: FileText }, { id: 'account', label: 'Account', icon: Settings },
]

/** Show an announced loading state while a lazy route is being downloaded. */
function Loading() { return <main aria-live="polite">Loading…</main> }

/** Render the signed-in navigation shell and route table for the learner workspace. */
function AppShell() {
  const location = useLocation(); const [open, setOpen] = useState(false)
  const menuButton = useRef<HTMLButtonElement>(null)
  const closeButton = useRef<HTMLButtonElement>(null)
  const profileLink = useRef<HTMLAnchorElement>(null)
  const wasOpen = useRef(false)

  // Wait for React to remove inert before restoring the toggle's focus.
  useLayoutEffect(() => {
    if (open) closeButton.current?.focus()
    else if (wasOpen.current) menuButton.current?.focus()
    wasOpen.current = open
  }, [open])

  useEffect(() => {
    if (!open) return
    const mobile = window.matchMedia('(max-width: 850px)')
    mobile.addEventListener('change', closeNavigation)
    return () => mobile.removeEventListener('change', closeNavigation)
  }, [open])

  /** Release the main workspace on dismissal, navigation or a change to desktop layout. */
  function closeNavigation() { setOpen(false) }

  /** Loop between the first and last drawer controls on short screens as well. */
  function handleNavigationKey(event: KeyboardEvent<HTMLElement>) {
    if (!open) return
    if (event.key === 'Escape') closeNavigation()
    if (event.key !== 'Tab') return
    const [start, end] = event.shiftKey ? [closeButton, profileLink] : [profileLink, closeButton]
    if (event.target === start.current) {
      event.preventDefault()
      end.current?.focus()
    }
  }

  const page = (location.pathname.replace('/', '') || 'dashboard') as Page
  const user = readStoredUser()
  const role = user.role
  const initials = (user.name ?? 'Learner').split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase()
  const visibleNavigation = role === 'admin' ? [...navigation, { id: 'admin' as Page, label: 'Administration', icon: ShieldCheck }] : navigation
  const pageLabel = visibleNavigation.find((item) => item.id === page)?.label ?? 'Workspace'
  useEffect(() => {
    const original = document.title
    document.title = `${pageLabel} · ${original}`
    return () => { document.title = original }
  }, [pageLabel])

  return <div className="app-shell">
    <a className="skip-link" href="#workspace-content">Skip to main content</a>
    {open && <div className="menu-backdrop" aria-hidden="true" onClick={closeNavigation} />}
    <aside id="workspace-navigation" className={open ? 'sidebar open' : 'sidebar'}
      role={open ? 'dialog' : undefined} aria-modal={open || undefined}
      aria-label="Workspace navigation" onKeyDown={handleNavigationKey}>
      <div className="brand">
        <div className="brand-mark"><Compass size={20} /></div>
        <span>pathway<span className="brand-dot">.</span></span>
        <button ref={closeButton} aria-label="Close navigation" className="close-menu" type="button" onClick={closeNavigation}><X size={18} /></button>
      </div>
      <div className="workspace-label">MY WORKSPACE</div>
      <nav aria-label="Primary navigation">
        {visibleNavigation.map(({ id, label, icon: Icon }) => <Link key={id}
          className={page === id ? 'nav-item active' : 'nav-item'} aria-current={page === id ? 'page' : undefined}
          to={`/${id === 'dashboard' ? '' : id}`} onClick={closeNavigation}>
          <Icon aria-hidden="true" size={18} /><span>{label}</span>
          {page === id && <ChevronRight aria-hidden="true" size={15} />}
        </Link>)}
      </nav>
      <div className="sidebar-bottom">
        <Link ref={profileLink} className="profile" onClick={closeNavigation} to="/account">
          <CircleUserRound aria-hidden="true" size={28} /><span><strong>{user.name ?? 'Account'}</strong><small>Privacy and sign out</small></span>
        </Link>
      </div>
    </aside>
    <div className="content" inert={open}>
      <header className="topbar">
        <button ref={menuButton} aria-controls="workspace-navigation" aria-expanded={open} aria-label="Open navigation" className="menu-button" type="button" onClick={() => setOpen(true)}><Menu aria-hidden="true" size={21} /></button>
        <div className="breadcrumb"><span>Workspace</span><ChevronRight aria-hidden="true" size={14} /><strong aria-live="polite" aria-atomic="true">{pageLabel}</strong></div>
        <div className="top-actions"><Link aria-label="Open account" className="avatar" to="/account">{initials}</Link></div>
      </header>
      <div id="workspace-content" tabIndex={-1}>
        <Suspense fallback={<Loading />}><Routes><AppRoute path="/" element={<Dashboard />} /><AppRoute path="/dashboard" element={<Dashboard />} /><AppRoute path="/courses" element={<Courses />} /><AppRoute path="/rvce" element={<RvceCatalog />} /><AppRoute path="/syllabus" element={<SyllabusSources />} /><AppRoute path="/resources" element={<Navigate to={{ pathname: '/syllabus', search: location.search, hash: location.hash }} replace />} /><AppRoute path="/concepts" element={<ConceptMap />} /><AppRoute path="/roadmap" element={<StudyRoadmap />} /><AppRoute path="/quizzes" element={<Navigate to="/" replace />} /><AppRoute path="/progress" element={<Navigate to="/" replace />} /><AppRoute path="/account" element={<Account />} /><AppRoute path="/exams" element={<Exams />} /><AppRoute path="/admin" element={<Admin />} /><AppRoute path="*" element={<Navigate to="/" replace />} /></Routes></Suspense>
      </div>
    </div>
  </div>
}

/** Remember the requested workspace until this sign-in completes. */
function SignInRedirect() {
  const { pathname, search, hash } = useLocation()
  return <Navigate to="/login" replace state={{ destination: { pathname, search, hash } }} />
}

/** Choose the learner workspace associated with the current browser session. */
function SessionRoutes() {
  const location = useLocation()
  const [token, setToken] = useState(() => localStorage.getItem('access_token'))

  useEffect(() => {
    /** Remount private views when another tab clears or replaces the session. */
    function syncSession(event: StorageEvent) {
      if (event.storageArea === localStorage && (event.key === 'access_token' || event.key === null)) {
        setToken(localStorage.getItem('access_token'))
      }
    }
    window.addEventListener('storage', syncSession)
    return () => window.removeEventListener('storage', syncSession)
  }, [])

  if (token && location.pathname === '/login') {
    const destination = location.state?.destination
    // SignInRedirect stores an internal router location, including its subject and evidence fragment.
    const path = destination?.pathname
    return <Navigate to={typeof path === 'string' && /^\/(?![\/\\])/.test(path) ? destination : '/'} replace />
  }
  return token ? <AppShell key={token} /> : <Routes>
    <AppRoute path="/login" element={<Login onSuccess={() => setToken(localStorage.getItem('access_token'))} />} />
    <AppRoute path="*" element={<SignInRedirect />} />
  </Routes>
}

/** Mount client-side routing and announce lazy page loads. */
export default function App() {
  return <BrowserRouter><Suspense fallback={<Loading />}><SessionRoutes /></Suspense></BrowserRouter>
}
