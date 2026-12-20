import { Activity, ArrowUpRight, Bell, ChartNoAxesCombined, CloudFog, GitBranch, Compass, House, LayoutGrid, Menu, Route, Shield, ShieldAlert, Sparkles, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { api, useApi } from '../api'
import { AlertList, ErrorState, Loading, Panel } from './UI'

export const navigation = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutGrid },
  { to: '/weather', label: 'Weather intelligence', icon: CloudFog },
  { to: '/route-risk', label: 'Live route risk', icon: GitBranch },
  { to: '/route-planner', label: 'Route planner', icon: Route },
  { to: '/risk-analysis', label: 'Risk analysis', icon: ShieldAlert },
  { to: '/assistant', label: 'AI assistant', icon: Sparkles },
  { to: '/analytics', label: 'Analytics', icon: ChartNoAxesCombined },
]

export function Brand() {
  return <Link to="/" className="brand" aria-label="FogGuard home">
    <span className="brand-mark"><Shield size={23} /><Activity size={13} /></span>
    <span>Fog<span className="brand-accent">Guard</span></span>
  </Link>
}

function AlertPreview() {
  const { state, retry } = useApi(api.overview)
  return <Panel title="Corridor alerts" description="Development sample">
    {state.status === 'ready' && <AlertList alerts={state.data.alerts} />}
    {state.status === 'loading' && <Loading />}
    {state.status === 'error' && <ErrorState message={state.message} retry={retry} />}
    <div className="panel-footer"><Link to="/risk-analysis" className="text-link">Open risk analysis <ArrowUpRight size={15} /></Link></div>
  </Panel>
}

export function Layout() {
  const location = useLocation()
  return <Workspace key={location.pathname} label={navigation.find(item => item.to === location.pathname)?.label ?? 'Workspace'} />
}

function Workspace({ label }: { label: string }) {
  const [menu, setMenu] = useState(false)
  const [alerts, setAlerts] = useState(false)
  const menuTrigger = useRef<HTMLButtonElement>(null)
  const menuClose = useRef<HTMLButtonElement>(null)
  const alertTrigger = useRef<HTMLButtonElement>(null)
  const { state } = useApi(api.health)
  useEffect(() => { if (menu) menuClose.current?.focus() }, [menu])
  function closeMenu() {
    setMenu(false)
    menuTrigger.current?.focus()
  }
  return <div className="app-shell" onKeyDown={event => {
    if (event.key === 'Escape') {
      if (menu) closeMenu()
      if (alerts) {
        setAlerts(false)
        alertTrigger.current?.focus()
      }
    }
  }}>
    <a className="skip-link" href="#content">Skip to content</a>
    {menu && <button className="nav-backdrop" type="button" tabIndex={-1} aria-label="Close menu" onClick={closeMenu} />}
    <aside id="sidebar" className={'sidebar' + (menu ? ' open' : '')}>
      <div className="sidebar-brand"><Brand /><button ref={menuClose} className="icon-button sidebar-close" aria-label="Close menu" onClick={closeMenu}><X size={20} /></button></div>
      <nav aria-label="Workspace">
        <p className="sidebar-label">Workspace</p>
        {navigation.map(({ to, label, icon: Icon }) =>
          <NavLink key={to} to={to} onClick={() => setMenu(false)}><Icon size={18} />{label}</NavLink>
        )}
      </nav>
      <div className="sidebar-bottom">
        <Link to="/"><House size={17} /> Home</Link>
        <div className="sidebar-status"><Compass size={18} /><div><strong>Colorado Rockies</strong><span>I-70 sample corridor</span></div></div>
      </div>
    </aside>
    <div className="workspace">
      <header className="topbar">
        <div className="topbar-left">
          <button ref={menuTrigger} className="icon-button mobile-menu" aria-label={menu ? "Close navigation menu" : "Open menu"} aria-expanded={menu} aria-controls="sidebar" onClick={() => setMenu(value => !value)}><Menu size={21} /></button>
          <span className="breadcrumb"><span className="breadcrumb-root">Workspace</span><span className="breadcrumb-divider">/</span> <strong>{label}</strong></span>
        </div>
        <div className="topbar-right">
          <span className="api-status" role="status"><i className={state.status === 'ready' ? 'online' : state.status === 'error' ? 'offline' : ''} />
            {state.status === 'ready' ? 'API connected' : state.status === 'error' ? 'API unavailable' : 'Checking API'}
          </span>
          <button ref={alertTrigger} className="icon-button top-alert" aria-label="Sample alerts" aria-expanded={alerts} aria-controls="top-alerts" onClick={() => setAlerts(value => !value)}><Bell size={18} /></button>
        </div>
        {alerts && <div className="alert-popover" id="top-alerts"><AlertPreview /></div>}
      </header>
      <main className="app-content" id="content" tabIndex={-1}><Outlet /></main>
    </div>
  </div>
}
