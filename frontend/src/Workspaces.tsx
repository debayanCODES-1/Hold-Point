import { useEffect, useRef, useState, type FormEvent } from 'react'
import { AudioLines, Camera, ClipboardCheck, FileText, History, MapPin, QrCode, Search, Truck } from 'lucide-react'
import { api, anchorName, errorText, kit, pretty, resultName, timeLabel, type Catalog, type Decision, type Spot, type Verdict } from './api'
import Capture from './Capture'
import { Recording, VerdictCard } from './Evidence'
import { Failure, Pending } from './ui'

function Heading({title, text}: {title:string; text:string}) {
  return <div className="page-heading"><div><h1>{title}</h1><p className="subhead">{text}</p></div></div>
}

function fileLabel(source:string) {
  return source.split('/').pop()!.replace('.png','').replace(/^ch(\d+)/, 'CH-$1').replace(/^del-(\d+).*/, 'DEL-$1').replace(/-(clean|blurred|glare|rotated)$/, ' · $1')
}

export function CheckWorkspace({mode,catalog,spot,scan,onSaved}: {
  mode:'equipment'|'delivery'; catalog:Catalog; spot:Spot|null; scan:()=>void; onSaved:()=>void
}) {
  const equipment = mode === 'equipment'
  const sources = catalog.photos.filter(p => equipment ? !p.includes('/del-') : p.endsWith('-packing-slip.png'))
  const [source, setSource] = useState(sources.find(p => p.includes(equipment ? 'ch04-clean' : 'del-003')) || sources[0] || '')
  const defaultFrame = (slip:string) => catalog.photos.find(p => p === slip.replace('packing-slip','counts')) || ''
  const [frame, setFrame] = useState(defaultFrame(source))
  const [camera, setCamera] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [verdicts, setVerdicts] = useState<Verdict[]>([])
  const resultRef = useRef<HTMLDivElement>(null)
  const sourceRef = useRef<HTMLSelectElement>(null)
  useEffect(() => {setVerdicts([]);setError('')}, [spot?.anchor_code])
  function changeSource(value:string) {setSource(value);setFrame(defaultFrame(value));setVerdicts([]);setError('')}
  async function run(image = source) {
    setBusy(true);setError('');setVerdicts([])
    try {
      const spot_qr = spot?.anchor_code || ''
      const results = equipment
        ? [await api<Verdict>('/checks/equipment',{spot_qr,image})]
        : (await api<{verdicts:Verdict[]}>('/checks/delivery',{spot_qr,packing_slip_image:image,frames:frame ? [frame] : []})).verdicts
      setVerdicts(results);onSaved()
      requestAnimationFrame(() => resultRef.current?.scrollIntoView({block:'start'}))
    } catch(e) {setError(errorText(e))} finally {setBusy(false)}
  }
  const retake = () => {setVerdicts([]);sourceRef.current?.focus();sourceRef.current?.scrollIntoView({block:'center'})}
  return <>
    <Heading title={equipment?'Equipment check':'Delivery check'} text={equipment?'Verify an equipment nameplate at its physical spot.':'Check each delivered line against the purchase order and unloading frame.'}/>
    <section className="panel work-panel"><div className="panel-head"><h2>{equipment?<ClipboardCheck size={19}/>:<Truck size={19}/>}Check inputs</h2></div>
      <div className="check-grid"><div className="form-stack">
        <div className="anchor-input"><MapPin size={19}/><div><strong>{spot?.name || 'No spot anchor selected'}</strong><small>{spot?'Resolved project anchor':'Scan a QR or use a printable fixture anchor.'}</small></div><button className="btn btn-white btn-small" disabled={busy} onClick={scan}><QrCode size={15}/>{spot?'Change':'Scan spot'}</button></div>
        <label className="field"><span>{equipment?'Nameplate fixture':'Packing slip'}</span><select ref={sourceRef} value={source} onChange={e=>changeSource(e.target.value)} disabled={busy}>{sources.map(p=><option key={p} value={p}>{fileLabel(p)}</option>)}</select></label>
        {!equipment && <label className="field"><span>Unloading frame</span><select value={frame} disabled={busy} onChange={e=>{setFrame(e.target.value);setVerdicts([])}}><option value="">No unloading frame</option>{catalog.photos.filter(p=>p.endsWith('-counts.png')).map(p=><option key={p} value={p}>{fileLabel(p)} · count frame</option>)}</select></label>}
        <div className="button-row"><button className="btn btn-ink" disabled={busy||!source} onClick={()=>void run()}>{equipment?<ClipboardCheck size={17}/>:<Truck size={17}/>} {busy?'Checking…':equipment?'Run equipment check':'Check delivery'}</button>
          {equipment&&<button className="btn btn-white" disabled={busy} onClick={()=>setCamera(true)}><Camera size={17}/>Use camera</button>}</div>
        {error && <Failure message={error}/>}
      </div><div className="capture-preview">{source && <img src={kit(source)} alt={equipment?'Selected synthetic nameplate':'Selected packing slip'}/>}
        {!equipment && frame && <img src={kit(frame)} alt="Selected unloading count frame"/>}</div></div>
    </section>
    <div ref={resultRef} className="check-results" aria-live="polite">{verdicts.map(v=><VerdictCard key={v.id} verdict={v} catalog={catalog} retake={retake}/>)}</div>
    {camera&&<Capture mode="photo" onClose={()=>setCamera(false)} onResult={value=>{setCamera(false);void run(value)}}/>}
  </>
}

export function Warehouse({catalog,onSaved}:{catalog:Catalog;onSaved:()=>void}) {
  const [query,setQuery] = useState('')
  const [result,setResult] = useState<Verdict|null>(null)
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const spoken = catalog.audio.find(p=>p.endsWith('/warehouse-query.wav'))
  async function search(body:{text:string}|{audio:string}) {
    setBusy(true);setResult(null);setError('')
    try {setResult(await api<Verdict>('/query/whereabouts',body));onSaved()} catch(e){setError(errorText(e))} finally {setBusy(false)}
  }
  function submit(e:FormEvent) {e.preventDefault();if(query.trim()) void search({text:query.trim()})}
  return <><Heading title="Warehouse lookup" text="Find an item’s latest bay scan and the storage record behind it."/>
    <section className="panel work-panel"><div className="panel-head"><h2><Search size={19}/>Inventory search</h2></div>
      <form className="form-stack" onSubmit={submit}><label className="field"><span>Item, model, equipment tag, or description</span><input list="inventory-keys" value={query} onChange={e=>setQuery(e.target.value)} maxLength={180} placeholder="e.g. ITEM-011" required/></label>
        <datalist id="inventory-keys">{catalog.items.map(row=><option key={row.item} value={row.item}>{row.model} · {row.description}</option>)}</datalist>
        <button className="btn btn-ink" disabled={busy||!query.trim()}><Search size={17}/>{busy?'Searching…':'Find item'}</button></form>
      {spoken&&<div className="audio-query"><div><h3>Synthetic spoken query</h3><p>Where is ITEM-011?</p></div><audio src={kit(spoken)} controls preload="none" aria-label="Synthetic warehouse question"/><button className="btn btn-white" disabled={busy} onClick={()=>void search({audio:spoken})}><AudioLines size={17}/>Ask with audio</button></div>}
      {error&&<Failure message={error}/>}</section>
    {result&&<VerdictCard verdict={result} catalog={catalog}/>}</>
}

export function Ledger({catalog,onSaved}:{catalog:Catalog;onSaved:()=>void}) {
  const recordings = catalog.audio.filter(p=>p.includes('/site-walk-'))
  const [selected,setSelected] = useState(recordings.find(p=>p.includes('02'))||recordings[0]||'')
  const [rows,setRows] = useState<Decision[]>([])
  const [loading,setLoading] = useState(true)
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [version,setVersion] = useState(0)
  useEffect(()=>{let active=true;setLoading(true);setError('')
    api<{decisions:Decision[]}>('/decisions').then(r=>{if(active)setRows(r.decisions)}).catch(e=>{if(active)setError(errorText(e))}).finally(()=>{if(active)setLoading(false)})
    return ()=>{active=false}
  },[version])
  async function ingest(){
    setBusy(true);setError('')
    try {await api('/decisions/ingest',{audio:selected});setVersion(v=>v+1);onSaved()} catch(e){setError(errorText(e))} finally{setBusy(false)}
  }
  return <><Heading title="Decision ledger" text="Trace a site decision to its recording and compare it with project records."/>
    <section className="panel work-panel"><div className="panel-head"><h2><AudioLines size={19}/>Site recordings</h2></div>
      <div className="form-stack"><label className="field"><span>Synthetic site walk</span><select value={selected} onChange={e=>setSelected(e.target.value)}>{recordings.map(p=><option value={p} key={p}>{pretty(p)}</option>)}</select></label>
        {selected&&<audio controls src={kit(selected)} preload="metadata" aria-label="Selected site walk"/>}
        <button className="btn btn-ink" disabled={!selected||busy||loading} onClick={()=>void ingest()}><FileText size={17}/>{busy?'Ingesting…':'Ingest recording'}</button></div>
    </section>{error&&<Failure message={error} retry={()=>setVersion(v=>v+1)}/>}
    <section className="section"><div className="section-heading"><h2>Recorded decisions</h2></div>
      {loading?<Pending/>:!rows.length?<div className="panel empty-inline"><AudioLines/><p>Ingest a site walk to add its timestamped decisions.</p></div>:rows.map(d=><article className="panel decision-card" key={d.id}>
        <div className="receipt-meta"><span>{d.speaker_role}</span><code>{d.status}</code></div><h3>{d.text}</h3><p>{d.entity_refs.join(', ')} · {d.spot_id?anchorName(catalog,d.spot_id):'Project-wide'}</p>
        <Recording source={d.source_recording} start={d.t_start} end={d.t_end}/>
        {d.conflicts.length>0&&<details className="evidence-box"><summary>Conflicting records ({d.conflicts.length})</summary><ul>{d.conflicts.map((c,i)=><li className="receipt" key={i}><strong>{c.ref} · {c.locator}</strong><p>{c.excerpt}</p></li>)}</ul></details>}</article>)}</section></>
}

export function HistoryView({catalog,revision,selectedId,onSelect}:{catalog:Catalog;revision:number;selectedId:string;onSelect:(s:string)=>void}) {
  const [rows,setRows] = useState<Verdict[]>([])
  const [detail,setDetail] = useState<Verdict|null>(null)
  const [filter,setFilter] = useState('')
  const [loading,setLoading] = useState(true)
  const [error,setError] = useState('')
  const [retry,setRetry] = useState(0)
  useEffect(()=>{let active=true;setLoading(true);setError('');setDetail(null)
    Promise.all([api<{verdicts:Verdict[]}>('/verdicts'), selectedId?api<Verdict>('/verdicts/'+encodeURIComponent(selectedId)):Promise.resolve(null)])
      .then(([list,v])=>{if(active){setRows(list.verdicts);setDetail(v)}}).catch(e=>{if(active)setError(errorText(e))}).finally(()=>{if(active)setLoading(false)})
    return ()=>{active=false}
  },[selectedId,revision,retry])
  const shown=rows.filter(v=>!filter||v.result===filter)
  return <><Heading title="Check history" text="Reopen saved verdicts, source evidence, and follow-up actions."/>
    {error&&<Failure message={error} retry={()=>setRetry(n=>n+1)}/>}
    {loading?<Pending/>:detail?<><button className="btn btn-white" onClick={()=>onSelect('')}>All checks</button><VerdictCard verdict={detail} catalog={catalog}/></>:
    <section className="panel work-panel"><div className="panel-head"><h2><History size={19}/>Recent checks</h2><label>Outcome <select value={filter} onChange={e=>setFilter(e.target.value)}><option value="">All outcomes</option>{(['GO','STOP','UNVERIFIABLE'] as const).map(o=><option key={o} value={o}>{resultName(o)}</option>)}</select></label></div>
      {!shown.length?<div className="empty-inline"><ClipboardCheck/><p>No matching checks yet.</p></div>:shown.map(v=><button className="recent-row" key={v.id} onClick={()=>onSelect(v.id)}><span className={'result-pill '+v.result}>{resultName(v.result)}</span><div><strong>{pretty(v.check_type)} · {v.reason_text}</strong><small>{timeLabel(v.created_at)}</small></div></button>)}</section>}</>
}
