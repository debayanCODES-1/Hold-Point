import { useCallback, useEffect, useState } from 'react'
import { Activity, AudioLines, Boxes, Building2, ChevronRight, ClipboardCheck, Clock3, Component, Crosshair, History, Layers3, LayoutDashboard, MapPin, Menu, PackageSearch, QrCode, ScanLine, Truck, WifiOff } from 'lucide-react'
import DemoSignIn from './DemoSignIn'
import PlantScene from './PlantScene'
import Capture from './Capture'
import { api, anchorName, errorText, pretty, resultName, timeLabel, type Catalog, type Screen, type Spot, type Verdict } from './api'
import { Failure, Modal, Pending } from './ui'
import { CheckWorkspace, Ledger, HistoryView, Warehouse } from './Workspaces'

const nav = [
  {id: 'overview', title:'Overview', icon:LayoutDashboard},
  {id: 'equipment', title:'Equipment check', icon:ScanLine},
  {id: 'delivery', title:'Delivery check', icon:Truck},
  {id: 'warehouse', title:'Warehouse lookup', icon:PackageSearch},
  {id: 'ledger', title:'Decision ledger', icon:AudioLines},
  {id: 'history', title:'Check history', icon:History},
] as const
const workflows = [
  {screen:'equipment', name:'Equipment check', text:'Verify a nameplate against the PO, drawing, and install location.', icon:ScanLine, color:'green'},
  {screen:'delivery', name:'Delivery check', text:'Compare the packing slip and unloading count before sign-off.', icon:Truck, color:'orange'},
  {screen:'warehouse', name:'Warehouse lookup', text:'Find an item’s last scanned bay and putaway record.', icon:Boxes, color:'blue'},
] as const
function currentScreen(): Screen {
  return nav.find(n => n.id === window.location.hash.slice(1))?.id || 'overview'
}

function Brand() {
  return <a className="brand" href="#overview" aria-label="Hold Point overview"><span className="brandmark" aria-hidden="true"><i/><i/><i/></span><span>HOLD<span className="brand-light">POINT</span></span></a>
}

export default function App() {
  const [demoSession, setDemoSession] = useState(() => sessionStorage.getItem('hold-point-demo-session') === 'active')
  if (!demoSession) return <DemoSignIn onContinue={() => { sessionStorage.setItem('hold-point-demo-session', 'active'); setDemoSession(true) }}/>
  return <FieldConsole onExitDemo={() => { sessionStorage.removeItem('hold-point-demo-session'); setDemoSession(false) }}/>
}

function FieldConsole({onExitDemo}: {onExitDemo: () => void}) {
  const [screen, setScreen] = useState<Screen>(currentScreen)
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [bootError, setBootError] = useState('')
  const [spot, setSpot] = useState<Spot | null>(null)
  const [spotOpen, setSpotOpen] = useState(false)
  const [mobileNav, setMobileNav] = useState(false)
  const [revision, setRevision] = useState(0)
  const [online, setOnline] = useState(navigator.onLine)
  const [selectedId, setSelectedId] = useState('')
  const load = useCallback(async () => {
    setBootError('')
    try { setCatalog(await api<Catalog>('/catalog')) }
    catch (err) { setBootError(errorText(err)) }
  }, [])
  useEffect(() => { void load() }, [load])
  useEffect(() => {
    const change = () => { setScreen(currentScreen()); setMobileNav(false); window.scrollTo(0, 0) }
    const connectivity = () => setOnline(navigator.onLine)
    window.addEventListener('hashchange', change); window.addEventListener('online', connectivity); window.addEventListener('offline', connectivity)
    return () => { window.removeEventListener('hashchange', change); window.removeEventListener('online', connectivity); window.removeEventListener('offline', connectivity) }
  }, [])
  function navigation() {
    return <nav aria-label="Main navigation">{nav.map(({id,title,icon:Icon},i) => <div key={id}>
      {(i === 0 || i === 4) && <p className="nav-label">{i === 0 ? 'Workspace' : 'Records'}</p>}
      <a href={'#'+id} onClick={() => { setMobileNav(false); setSelectedId('') }} aria-current={screen === id ? 'page' : undefined} className={'nav-link '+(screen === id ? 'active' : '')}><Icon size={19}/>{title}</a>
    </div>)}</nav>
  }
  const title = nav.find(n => n.id === screen)!.title
  const bump = () => setRevision(n => n + 1)
  const openHistory = (id: string) => {setSelectedId(id); window.location.hash = 'history'}
  return <div className="shell">
    <a className="skip-link" href="#content" onClick={e => {e.preventDefault(); document.getElementById('content')?.focus()}}>Skip to content</a>
    <aside className="rail">
      <div className="rail-brand"><Brand/><span className="rail-sub">Field operations</span></div>
      {navigation()}
      <div className="rail-project"><span className="project-icon"><Building2 size={19}/></span><div><strong>{catalog?.project.replace(/ East Wing$/, '') || 'Project workspace'}</strong><small>{catalog?.project.endsWith('East Wing') ? 'East Wing project' : 'Construction project'}</small></div></div>
    </aside>
    <div className="stage">
      <header className="topbar">
        <button className="icon-btn menu-toggle" onClick={() => setMobileNav(true)} aria-label="Open navigation"><Menu size={22}/></button>
        <span className="breadcrumb"><Layers3 size={16}/><span>Workspace</span><span className="slash">/</span><b>{title}</b></span>
        <div className="topbar-actions">
          <div className="mode-tag">{online ? <span className="live-dot"/> : <WifiOff size={14}/>} {online ? 'Fixture mode' : 'Offline'}</div>
          <button className="demo-exit" type="button" onClick={onExitDemo}>Exit demo</button>
        </div>
      </header>
      <main id="content" tabIndex={-1} className="main-content">
        {bootError ? <Failure message={bootError} retry={() => void load()}/> : !catalog ? <Pending/> : <>
          {screen === 'overview' && <Overview catalog={catalog} spot={spot} scan={() => setSpotOpen(true)} revision={revision} openHistory={openHistory}/>}
          {(screen === 'equipment' || screen === 'delivery') && <CheckWorkspace key={screen} mode={screen} catalog={catalog} spot={spot} scan={() => setSpotOpen(true)} onSaved={bump}/>}
          {screen === 'warehouse' && <Warehouse catalog={catalog} onSaved={bump}/>}
          {screen === 'ledger' && <Ledger catalog={catalog} onSaved={bump}/>}
          {screen === 'history' && <HistoryView catalog={catalog} revision={revision} selectedId={selectedId} onSelect={setSelectedId}/>}
        </>}
      </main>
    </div>
    {mobileNav && <Modal title="Field navigation" onClose={() => setMobileNav(false)}><div className="mobile-nav">{navigation()}</div></Modal>}
    {spotOpen && catalog && <SpotDialog catalog={catalog} spot={spot} onClose={() => setSpotOpen(false)} onSpot={value => {setSpot(value); setSpotOpen(false)}}/>}
  </div>
}

function Overview({catalog,spot,scan,revision,openHistory}: {catalog: Catalog; spot: Spot | null; scan: () => void; revision: number; openHistory: (id:string)=>void}) {
  const [history, setHistory] = useState<Verdict[]>([])
  const [error,setError] = useState('')
  const [loading,setLoading] = useState(true)
  const [retry,setRetry] = useState(0)
  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    api<{verdicts: Verdict[]}>('/verdicts').then(data => {if(active) setHistory(data.verdicts)}).catch(err => {if(active) setError(errorText(err))}).finally(() => {if(active) setLoading(false)})
    return () => {active = false}
  }, [revision,retry])
  const tags = Object.values(catalog.drawings).flatMap(d => Object.values(d.grids))
  const model = catalog.items.find(item => item.model === 'YK-450-AX')
  return <>
    <div className="page-heading"><div><p className="eyebrow"><span/>Field operations</p><h1>Field overview</h1><p className="subhead">Pre-flight checks for {catalog.project}.</p></div><button className="btn btn-white" onClick={scan}><QrCode size={18}/>{spot ? spot.name : 'Scan spot'}</button></div>
    <section className="hero">
      <div className="hero-copy"><div className="hero-label"><span className="crossline"/>Installation check</div>
        <h2>Verify before<br/><em>installation.</em></h2>
        <p>Match equipment to its approved records and physical location.</p>
        <a className="btn btn-lime" href="#equipment"><ScanLine size={19}/>Start equipment check</a>
      </div>
      <div className="hero-visual"><PlantScene/></div>
      {model && tags.some(t => t.tag === 'CH-04') && <div className="model-caption"><Component size={15}/><span>CH-04 <b>/</b> {model.model}</span></div>}
    </section>
    <section className="section"><div className="section-heading"><div><p className="section-kicker">Operations</p><h2>Field workflows</h2></div></div>
      <div className="workflow-grid">{workflows.map(({screen:name,name:title,text,icon:Icon,color}) => <a className={'workflow '+color} href={'#'+name} key={name}>
        <div className="workflow-top"><div className="workflow-icon"><Icon size={23}/></div><ChevronRight size={17} className="workflow-chevron"/></div>
        <h3>{title}</h3><p>{text}</p>
      </a>)}</div>
    </section>
    <div className="overview-bottom"><section className="panel recent"><div className="panel-head"><h2><Activity size={18}/>Recent checks</h2><a href="#history">View history</a></div>
      {error ? <Failure message={error} retry={() => setRetry(n=>n+1)}/> : loading ? <Pending label="Loading checks…"/> : !history.length ? <div className="empty-inline"><ClipboardCheck size={25}/><div><strong>No checks yet</strong><p>Completed checks and their evidence appear here.</p></div></div> :
        history.slice(0,3).map(v => <button className="recent-row" key={v.id} onClick={() => openHistory(v.id)}><span className={'result-pill '+v.result}>{resultName(v.result)}</span><div><strong>{pretty(v.check_type)}</strong><small>{timeLabel(v.created_at)}</small></div><ChevronRight size={15}/></button>)}
    </section><section className="panel anchor-summary"><div className="panel-head"><h2><Crosshair size={18}/>Spot anchor</h2></div><div className="anchor-state"><MapPin size={21}/><div><strong>{spot?.name || 'Select a physical spot'}</strong><p>{spot ? 'Resolved from project QR' : Object.keys(catalog.anchors).length+' printable project anchors'}</p></div></div><button className="text-button" onClick={scan}>{spot ? 'Change anchor' : 'Choose anchor'}</button></section></div>
  </>
}

function SpotDialog({catalog,spot,onSpot,onClose}:{catalog:Catalog;spot:Spot|null;onSpot:(s:Spot)=>void;onClose:()=>void}) {
  const [selected,setSelected] = useState(spot?.id || (catalog.anchors['l3-plant'] ? 'l3-plant' : Object.keys(catalog.anchors)[0]))
  const [input,setInput] = useState('')
  const [camera,setCamera] = useState(false)
  const [busy,setBusy] = useState(false)
  const [err,setErr] = useState('')
  const anchor = catalog.anchors[selected]
  async function resolve(payload:string) {
    setBusy(true);setErr('')
    try {
      const data = await api<Spot | {spot:Spot}>('/spots/resolve', {qr_payload:payload})
      const resolved = 'spot' in data ? data.spot : data
      onSpot({...resolved,anchor_code:payload})
    } catch(e) {setErr(errorText(e))} finally {setBusy(false)}
  }
  if(camera) return <Capture mode="qr" onResult={value => {setCamera(false); void resolve(value)}} onClose={() => setCamera(false)}/>
  return <Modal title="Resolve spot anchor" onClose={onClose}><p className="muted">Scan a printed QR or use a project anchor for the fixture run.</p>
    <button className="btn btn-ink" onClick={() => setCamera(true)} disabled={busy}><QrCode size={18}/>Scan printed QR</button>
    <label className="field"><span>Project anchor</span><select value={selected} onChange={e => {setSelected(e.target.value);setInput('')}}>{Object.keys(catalog.anchors).map(k => <option key={k} value={k}>{anchorName(catalog,k)}</option>)}</select></label>
    {anchor && <div className="anchor-print"><img src={'/kit/'+anchor.path} alt={'Printable QR for '+anchorName(catalog,selected)}/><div><strong>{anchorName(catalog,selected)}</strong><a download href={'/kit/'+anchor.path}>Download printable QR</a></div></div>}
    <details className="advanced"><summary>Enter QR payload manually</summary><label className="field"><span>QR payload</span><input value={input} onChange={e => setInput(e.target.value)} placeholder="HP1|spot:…"/></label></details>
    {err && <Failure message={err}/>}
    <button className="btn btn-ink full" disabled={busy || (!input.trim() && !anchor)} onClick={() => void resolve(input.trim() || anchor.qr_payload)}><MapPin size={17}/>{busy ? 'Resolving…' : 'Use this anchor'}</button>
  </Modal>
}
