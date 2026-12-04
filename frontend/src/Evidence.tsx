import { useRef, useState } from 'react'
import { AlertOctagon, AlertTriangle, Bell, Check, CheckCircle2, ChevronDown, Clipboard, Download, FileText, FolderOpen, Mic, Play, RotateCcw, Square, Tag } from 'lucide-react'
import { api, errorText, kit, pretty, resultName, seconds, type ActionDraft, type Catalog, type Receipt, type Verdict } from './api'
import { Failure } from './ui'

export function Recording({source,start,end}:{source:string;start:number;end:number}) {
  const ref = useRef<HTMLAudioElement>(null)
  const [playing,setPlaying] = useState(false)
  const [error,setError] = useState('')
  async function toggle() {
    const audio = ref.current!
    if(playing) {audio.pause();return}
    setError('')
    try {audio.currentTime=start; await audio.play()} catch {setError('Playback is unavailable for this recording.')}
  }
  return <div className="recording"><audio preload="metadata" ref={ref} src={kit(source)} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} onTimeUpdate={e => {if (end > start && e.currentTarget.currentTime >= end) e.currentTarget.pause()}}/>
    <button className="btn btn-small btn-white" onClick={() => void toggle()}>{playing ? <Square size={14}/> : <Play size={14}/>} {playing ? 'Pause clip' : 'Play excerpt'} <code>{seconds(start)}–{seconds(end)}</code></button>
    {error && <Failure message={error}/>}</div>
}

function EvidenceItem({e,catalog}:{e:Receipt;catalog:Catalog}) {
  const [size,setSize] = useState([1040,750])
  const drawingKey = Object.keys(catalog.drawings).find(k => [e.ref,e.locator,e.crop_path].some(v=>v?.includes(k)))
  const drawing = e.kind==='drawing' && drawingKey ? catalog.drawings[drawingKey] : undefined
  const cell = drawing && Object.entries(drawing.grids).find(([grid])=> e.locator.includes(grid) || e.excerpt.includes(grid))?.[1]
  const photo = e.kind==='photo' && catalog.photos.find(p=>e.crop_path===p||e.ref.includes(p)||e.ref===p.split('/').pop())
  const recording = e.kind==='recording' && catalog.audio.find(p=>e.ref.includes(p.split('/').pop()!) || e.crop_path===p)
  const times = e.locator.match(/\d+(?:\.\d+)?/g)?.map(Number) || []
  return <li className="receipt"><div className="receipt-meta"><span>{pretty(e.kind)}</span><code>{e.locator}</code></div><strong>{e.ref}</strong><p>{e.excerpt}</p>
    {drawing && <a className="drawing" href={kit(drawing.path)} target="_blank" rel="noreferrer" aria-label={'Open drawing '+drawingKey}><img src={kit(drawing.path)} onLoad={ev=>setSize([ev.currentTarget.naturalWidth,ev.currentTarget.naturalHeight])} alt={'Drawing '+drawingKey}/>
      {cell && <span className="grid-highlight" style={{left:cell.bbox[0]*100/size[0]+'%',top:cell.bbox[1]*100/size[1]+'%',width:(cell.bbox[2]-cell.bbox[0])*100/size[0]+'%',height:(cell.bbox[3]-cell.bbox[1])*100/size[1]+'%'}}/>}</a>}
    {photo && <a href={kit(photo)} target="_blank" rel="noreferrer"><img className="photo-evidence" src={kit(photo)} alt={pretty(photo)}/></a>}
    {recording && <Recording source={recording} start={times[0]||0} end={times[1]||0}/>}
  </li>
}

function downloadDraft(draft:ActionDraft) {
  const receipts = draft.evidence.map(e=>e.ref+' · '+e.locator+'\n'+e.excerpt).join('\n\n')
  const blob = new Blob([draft.text+'\n\nEvidence\n'+receipts+'\n\nTrace '+draft.trace_id],{type:'text/plain;charset=utf-8'})
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href=url;link.download=draft.type+'-'+draft.id+'.txt';link.click()
  window.setTimeout(()=>URL.revokeObjectURL(url),1000)
}
export function VerdictCard({verdict:v,catalog,retake}:{verdict:Verdict;catalog:Catalog;retake?:()=>void}) {
  const [draft,setDraft] = useState<ActionDraft|null>(null)
  const [busy,setBusy] = useState('')
  const [error,setError] = useState('')
  const [copied,setCopied] = useState(false)
  const Icon = v.result==='GO' ? CheckCircle2 : v.result==='STOP' ? AlertOctagon : AlertTriangle
  async function action(type:string) {
    setBusy(type);setError('');setCopied(false);setDraft(null)
    try {setDraft(await api<ActionDraft>('/actions/'+type,{verdict_id:v.id}))}
    catch (err) {setError(errorText(err))} finally {setBusy('')}
  }
  const actions = [
    {type:'hold_tag',label:'Hold tag',icon:Tag}, {type:'discrepancy_note',label:'Discrepancy note',icon:FileText},
    {type:'rfi_draft',label:'Draft RFI',icon:Clipboard}, {type:'notify',label:'Notification draft',icon:Bell}
  ]
  return <article className={'verdict '+v.result}>
    <div className="verdict-band"><Icon size={28}/><div><p className="mono">{pretty(v.check_type)}</p><h2>{resultName(v.result)}</h2></div></div>
    <div className="verdict-body"><h3>{v.reason_text}</h3>{v.next_step && <div className="next-step"><strong>Next step</strong><p>{v.next_step}</p></div>}
      {v.answer && v.answer!==v.reason_text && <p>{v.answer}</p>}
      <details className="evidence-box"><summary><FolderOpen size={17}/>Why this result<span>{v.evidence.length} receipts</span><ChevronDown size={16}/></summary>
        <ul>{v.evidence.map((e,i)=><EvidenceItem key={e.id||i} e={e} catalog={catalog}/>)}</ul>
        <p className="trace">Trace <code>{v.trace_id}</code></p>
      </details>
      <div className="verdict-actions">{actions.map(({type,label,icon:ActionIcon})=><button className="btn btn-small btn-white" key={type} disabled={!!busy} onClick={()=>void action(type)}><ActionIcon size={15}/>{busy===type?'Preparing…':label}</button>)}
      {retake && <button className="btn btn-small btn-white" onClick={retake}><RotateCcw size={15}/>Retake</button>}</div>
      {error && <Failure message={error}/>}
      {draft && <div className="draft" role="status"><h4>{pretty(draft.type)}</h4><p>{draft.text}</p><div className="button-row">
        <button className="btn btn-small btn-white" onClick={()=>void navigator.clipboard.writeText(draft.text).then(()=>setCopied(true)).catch(()=>setError('Clipboard unavailable. Download the draft instead.'))}>{copied?<Check size={14}/>:<Clipboard size={14}/>} {copied?'Copied':'Copy text'}</button>
        <button className="btn btn-small btn-white" onClick={()=>downloadDraft(draft)}><Download size={14}/>Download</button></div></div>}
    </div>
  </article>
}
