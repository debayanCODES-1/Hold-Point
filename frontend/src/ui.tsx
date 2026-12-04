import { useEffect, useId, useRef, type ReactNode } from 'react'
import { AlertCircle, LoaderCircle, X } from 'lucide-react'

export function Failure({message, retry}: {message: string; retry?: () => void}) {
  return <div className="error-box" role="alert"><AlertCircle size={18}/><span>{message}</span>{retry && <button type="button" onClick={retry}>Retry</button>}</div>
}

export function Pending({label = 'Loading workspace…'}: {label?: string}) {
  return <div className="loading" role="status"><LoaderCircle className="spin" size={19}/>{label}</div>
}

export function Modal({title, onClose, children}: {title: string; onClose: () => void; children: ReactNode}) {
  const ref = useRef<HTMLDivElement>(null)
  const close = useRef(onClose)
  const titleId = useId()
  close.current = onClose
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const dialog = ref.current!
    dialog.focus()
    function keys(e: KeyboardEvent) {
      if (e.key === 'Escape') { e.preventDefault(); close.current(); return }
      if (e.key !== 'Tab') return
      const nodes = Array.from(dialog.querySelectorAll<HTMLElement>('button:not(:disabled),a[href],select:not(:disabled),input:not(:disabled),textarea,summary,[tabindex="0"]'))
        .filter(el => el.getClientRects().length > 0)
      if (!nodes.length) { e.preventDefault(); return }
      if (e.shiftKey && (document.activeElement === nodes[0] || document.activeElement === dialog)) { e.preventDefault(); nodes[nodes.length - 1].focus() }
      else if (!e.shiftKey && document.activeElement === nodes[nodes.length - 1]) { e.preventDefault(); nodes[0].focus() }
    }
    dialog.addEventListener('keydown', keys)
    return () => { document.body.style.overflow = overflow; dialog.removeEventListener('keydown', keys); previous?.focus() }
  }, [])
  return <div className="overlay" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}>
    <div ref={ref} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className="dialog">
      <div className="dialog-header"><h2 id={titleId}>{title}</h2><button className="icon-btn" aria-label="Close dialog" onClick={onClose}><X size={20}/></button></div>
      {children}
    </div>
  </div>
}
