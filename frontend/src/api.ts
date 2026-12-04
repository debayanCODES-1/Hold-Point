export type Screen = 'overview' | 'equipment' | 'delivery' | 'warehouse' | 'ledger' | 'history'
export type Outcome = 'GO' | 'STOP' | 'UNVERIFIABLE'
export type Anchor = {name?: string; path: string; qr_payload: string}
export type Drawing = {path: string; grids: Record<string, {tag: string; spot_id: string; bbox: number[]}>}
export type Catalog = {
  project: string; fixture_time: string; anchors: Record<string, Anchor>; photos: string[]; audio: string[]
  drawings: Record<string, Drawing>; items: {item: string; description: string; model: string}[]
}
export type Receipt = {id?: string; kind: string; ref: string; locator: string; excerpt: string; crop_path?: string | null}
export type Verdict = {
  id: string; check_type: string; result: Outcome; reason_code: string; reason_text: string
  confidence: number; abstain_reason?: string | null; next_step?: string | null; created_at: string
  evidence: Receipt[]; trace_id: string; answer?: string; audit?: unknown
}
export type Decision = {
  id: string; text: string; spot_id: string | null; entity_refs: string[]; source_recording: string
  t_start: number; t_end: number; speaker_role: string; status: string; conflicts: Receipt[]; evidence?: Receipt[]
}
export type ActionDraft = {id: string; type: string; text: string; verdict_id: string; trace_id: string; evidence: Receipt[]}
export type Spot = {id: string; name: string; anchor_code: string}

function deviceId(): string | undefined {
  try {
    const previous = localStorage.getItem('hp-device')
    if (previous) return previous
    const id = crypto.randomUUID()
    localStorage.setItem('hp-device', id)
    return id
  } catch { return undefined }
}

export async function api<T>(path: string, body?: object): Promise<T> {
  const headers = new Headers({Accept: 'application/json'})
  const id = deviceId()
  if (id) headers.set('X-Device-ID', id)
  if (body) headers.set('Content-Type', 'application/json')
  let response: Response
  try {
    response = await fetch('/api' + path, {method: body ? 'POST' : 'GET', headers, body: body ? JSON.stringify(body) : undefined, cache: 'no-store'})
  } catch { throw new Error('Cannot reach the field server. Reconnect to the site network and retry.') }
  const data = await response.json().catch(() => null)
  if (!response.ok || data == null) {
    throw new Error(typeof data?.detail === 'string' ? data.detail : 'The request could not be completed (HTTP ' + response.status + ').')
  }
  return data as T
}

export function errorText(error: unknown) {
  return error instanceof Error ? error.message : 'The request could not be completed.'
}
export function kit(path: string) {
  return '/kit/' + path.replace(/^\/?kit\//, '').replace(/^\/+/, '').split('/').map(encodeURIComponent).join('/')
}
export function pretty(value: string) {
  const words = value.replace(/\.[a-z0-9]+$/i, '').split('/').pop()!.replace(/[_-]+/g, ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}
export function resultName(value: Outcome) { return value === 'UNVERIFIABLE' ? "CAN’T VERIFY" : value }
export function anchorName(catalog: Catalog, key: string) {
  return catalog.anchors[key]?.name || pretty(key)
}
export function timeLabel(iso: string) {
  const date = new Date(iso)
  return isNaN(date.valueOf()) ? iso : new Intl.DateTimeFormat(undefined, {dateStyle:'medium', timeStyle:'short'}).format(date)
}
export function seconds(n: number) {
  const s = Math.floor(n)
  return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0')
}
