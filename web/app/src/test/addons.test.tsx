// The add-ons: the area's answers after a tap, the dusk-alert button, the no-signal line, and the service worker.
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { OfflineBanner } from '../components/OfflineBanner'
import { PushOptIn } from '../components/PushOptIn'
import { TonightView } from '../components/TonightCard'
import * as push from '../lib/push'
import type { FrostReportResponse } from '../types'
import { contractTonight } from './fixtures'

const reply = (area: FrostReportResponse['area']): FrostReportResponse => ({
  reportId: 'r',
  area,
  weSaid: { frostProb: 0.71, chancePct: 71, band: 'red' },
})

function card(area: FrostReportResponse['area']) {
  const onAnswer = vi.fn(() => Promise.resolve(reply(area)))
  render(
    <MemoryRouter>
      <TonightView data={contractTonight()} onAnswer={onAnswer} />
    </MemoryRouter>,
  )
  fireEvent.click(screen.getByRole('button', { name: 'Yes' }))
  return waitFor(() => expect(screen.getByText(/You said/)).toBeTruthy())
}

describe('the area’s answers after a morning tap', () => {
  it('shows how the area answered once someone else has answered too', async () => {
    await card({ yes: 4, no: 1, unsure: 2 })
    expect(screen.getByText(/In your area this morning: 4 said yes, 1 said no\./)).toBeTruthy()
    expect(screen.queryByText(/demo answers/)).toBeNull()
  })

  it('says so when the count includes demo answers', async () => {
    await card({ yes: 12, no: 3, unsure: 0, simulated: true })
    expect(screen.getByText(/12 said yes, 3 said no\. This count includes demo answers\./)).toBeTruthy()
  })

  it('shows no count when this farmer is the only one', async () => {
    await card({ yes: 1, no: 0, unsure: 0 })
    expect(screen.queryByText(/In your area/)).toBeNull()
  })
})

describe('the dusk-alert button', () => {
  afterEach(() => vi.restoreAllMocks())

  it('is not there when the phone cannot or the server does not offer it', async () => {
    const offered = vi.spyOn(push, 'pushOffered').mockResolvedValue(false)
    const { container } = render(<PushOptIn farmerId="f_me" />)
    await waitFor(() => expect(offered).toHaveBeenCalled())
    expect(container.textContent).toBe('')
  })

  it('turns alerts on for this farmer, says what silence means, and can turn them off', async () => {
    vi.spyOn(push, 'pushOffered').mockResolvedValue(true)
    vi.spyOn(push, 'pushStatus').mockResolvedValue('off')
    const on = vi.spyOn(push, 'enablePush').mockResolvedValue('on')
    const off = vi.spyOn(push, 'disablePush').mockResolvedValue('off')
    render(<PushOptIn farmerId="f_me" />)
    const button = await screen.findByRole('button', { name: 'Get the dusk alert on this phone' })
    expect(screen.getByText(/No alert does not mean no frost/)).toBeTruthy()
    fireEvent.click(button)
    await screen.findByText('Dusk alerts are on for this phone')
    expect(on).toHaveBeenCalledWith('f_me', 'en')
    fireEvent.click(screen.getByRole('button', { name: 'Turn off' }))
    await screen.findByRole('button', { name: 'Get the dusk alert on this phone' })
    expect(off).toHaveBeenCalledWith('f_me')
  })

  it('explains a browser block and a failure instead of pretending', async () => {
    vi.spyOn(push, 'pushOffered').mockResolvedValue(true)
    vi.spyOn(push, 'pushStatus').mockResolvedValue('off')
    vi.spyOn(push, 'enablePush').mockRejectedValueOnce(new Error('down')).mockResolvedValueOnce('denied')
    render(<PushOptIn farmerId="f_me" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Get the dusk alert on this phone' }))
    await screen.findByText(/could not be changed/)
    fireEvent.click(screen.getByRole('button', { name: 'Get the dusk alert on this phone' }))
    await screen.findByText(/blocked for this site/)
  })
})

describe('no signal', () => {
  it('says the card is the saved copy only while the phone is offline', () => {
    const onLine = vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(true)
    const { container, unmount } = render(<OfflineBanner />)
    expect(container.textContent).toBe('')
    unmount()
    onLine.mockReturnValue(false)
    render(<OfflineBanner />)
    expect(screen.getByRole('status').textContent).toMatch(/No signal\. This is the last card saved on this phone\./)
  })
})

// ------------------------------------------------------------------ public/sw.js, run against a small fake of its world
type Handler = (event: Record<string, unknown>) => unknown

function worker() {
  const stores = new Map<string, Map<string, Response>>()
  const open = async (name: string) => {
    if (!stores.has(name)) stores.set(name, new Map())
    const store = stores.get(name)!
    const key = (k: string | Request) => (typeof k === 'string' ? k : k.url)
    return {
      match: async (k: string | Request) => store.get(key(k))?.clone(),
      put: async (k: string | Request, r: Response) => void store.set(key(k), r),
      delete: async (k: string | Request) => store.delete(key(k)),
      keys: async () => [...store.keys()],
    }
  }
  const handlers: Record<string, Handler> = {}
  const shown: { title: string; options: { body: string; tag: string; lang: string } }[] = []
  const self = {
    addEventListener: (name: string, f: Handler) => void (handlers[name] = f),
    skipWaiting: vi.fn(),
    location: { origin: 'https://app.example' },
    clients: { claim: vi.fn(), matchAll: vi.fn(async () => []), openWindow: vi.fn() },
    registration: {
      scope: 'https://app.example/',
      showNotification: async (title: string, options: { body: string; tag: string; lang: string }) => void shown.push({ title, options }),
    },
  }
  const caches = { open, keys: async () => [...stores.keys()], delete: async (n: string) => stores.delete(n) }
  const fetcher = vi.fn<(input: string | Request, init?: RequestInit) => Promise<Response>>()
  const source = readFileSync(resolve(process.cwd(), 'public/sw.js'), 'utf8')
  new Function('self', 'caches', 'fetch', source)(self, caches, fetcher)

  async function get(url: string, headers: Record<string, string> = {}): Promise<Response | undefined> {
    let answer: Promise<Response> | undefined
    const waits: Promise<unknown>[] = []
    handlers.fetch({
      request: new Request(url, { headers }),
      respondWith: (r: Promise<Response>) => void (answer = r),
      waitUntil: (p: Promise<unknown>) => void waits.push(p),
    })
    const response = await answer
    await Promise.all(waits)
    return response
  }
  async function push() {
    let done: Promise<unknown> = Promise.resolve()
    handlers.push({ waitUntil: (p: Promise<unknown>) => void (done = p) })
    await done
  }
  return { get, push, fetcher, shown, open, self, handlers }
}

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
const TONIGHT = 'https://api.example/v1/tonight?farmerId=f_me'

describe('the service worker', () => {
  it('answers from the network, and from the saved copy only when the network fails', async () => {
    const w = worker()
    w.fetcher.mockResolvedValueOnce(json({ night: 1 }))
    expect(await (await w.get(TONIGHT))!.json()).toEqual({ night: 1 })
    w.fetcher.mockResolvedValueOnce(json({ night: 2 }))
    expect(await (await w.get(TONIGHT))!.json()).toEqual({ night: 2 }) // online: always the fresh answer
    w.fetcher.mockRejectedValueOnce(new TypeError('offline'))
    expect(await (await w.get(TONIGHT))!.json()).toEqual({ night: 2 }) // offline: the last saved one
    w.fetcher.mockResolvedValueOnce(json({ error: 'x' }, 503))
    expect(await (await w.get(TONIGHT))!.json()).toEqual({ night: 2 }) // server down: the last saved one
  })

  it('passes a failure through when nothing was saved, and never saves an error', async () => {
    const w = worker()
    w.fetcher.mockResolvedValueOnce(json({ error: 'x' }, 500))
    expect((await w.get(TONIGHT))!.status).toBe(500)
    w.fetcher.mockRejectedValueOnce(new TypeError('offline'))
    await expect(w.get(TONIGHT)).rejects.toThrow('offline')
  })

  it('leaves writes, other sites and other API routes alone', async () => {
    const w = worker()
    expect(await w.get('https://api.example/v1/runs?date=2026-12-19')).toBeUndefined()
    expect(await w.get('https://elsewhere.example/thing.json')).toBeUndefined()
    let answered = false
    w.handlers.fetch({ request: new Request(TONIGHT, { method: 'POST' }), respondWith: () => void (answered = true), waitUntil: () => {} })
    expect(answered).toBe(false)
    expect(w.fetcher).not.toHaveBeenCalled()
  })

  it('saves a voice note once, by its path, and plays it back with no signal', async () => {
    const w = worker()
    const clip = new Uint8Array([1, 2, 3, 4, 5, 6, 7, 8])
    w.fetcher.mockResolvedValueOnce(new Response(clip, { headers: { 'Content-Type': 'audio/mpeg' } }))
    const first = await w.get('https://bucket.example/audio/v1/hi/n71.mp3?X-Amz-Signature=aaa')
    expect(new Uint8Array(await first!.arrayBuffer())).toEqual(clip)
    const again = await w.get('https://bucket.example/audio/v1/hi/n71.mp3?X-Amz-Signature=bbb', { Range: 'bytes=2-5' })
    expect(w.fetcher).toHaveBeenCalledTimes(1) // a new signature, the same saved clip
    expect(again!.status).toBe(206)
    expect(again!.headers.get('Content-Range')).toBe('bytes 2-5/8')
    expect(new Uint8Array(await again!.arrayBuffer())).toEqual(new Uint8Array([3, 4, 5, 6]))
  })

  it('a push shows tonight’s chance and action from our own API, in the farmer’s language', async () => {
    const w = worker()
    const meta = await w.open('frost-meta')
    await meta.put('/frost-meta', json({ farmerId: 'f_me', apiUrl: 'https://api.example', lang: 'hi' }))
    w.fetcher.mockResolvedValueOnce(json({ alert: { chancePct: 71, text: { en: 'Move your next watering.', hi: 'अगला पानी आज शाम दें।' } } }))
    await w.push()
    expect(w.fetcher.mock.calls[0][0]).toBe(TONIGHT)
    expect(w.shown).toEqual([{ title: 'आज रात पाले का खतरा 71%', options: expect.objectContaining({ body: 'अगला पानी आज शाम दें।', tag: 'frost-tonight', lang: 'hi' }) }])
    w.fetcher.mockRejectedValueOnce(new TypeError('offline'))
    expect(await (await w.get(TONIGHT))!.json()).toMatchObject({ alert: { chancePct: 71 } }) // and the card opens offline
  })

  it('a push still shows a notice when the card cannot be fetched or nobody is set up', async () => {
    const w = worker()
    await w.push()
    expect(w.shown[0].title).toBe('आज रात की पाला सूचना आ गई है')
    const meta = await w.open('frost-meta')
    await meta.put('/frost-meta', json({ farmerId: 'f_me', apiUrl: 'https://api.example', lang: 'en' }))
    w.fetcher.mockResolvedValueOnce(json({ error: 'x' }, 500))
    await w.push()
    expect(w.shown[1]).toEqual({ title: 'Tonight’s frost call is ready', options: expect.objectContaining({ body: 'Tap to open your card.' }) })
    expect(w.fetcher).toHaveBeenCalledTimes(1)
  })
})

describe('the Android app link and the screen transitions', () => {
  afterEach(() => vi.unstubAllEnvs())

  it('offers the APK only when the build was given its address', async () => {
    const { GetApp } = await import('../components/GetApp')
    const none = render(<GetApp />)
    expect(none.container.textContent).toBe('')
    none.unmount()
    vi.stubEnv('VITE_APK_URL', 'https://example.org/frost-alert.apk')
    render(<GetApp />)
    expect(screen.getByRole('link', { name: /Get the Android app/ }).getAttribute('href')).toBe('https://example.org/frost-alert.apk')
  })

  it('each screen has its own farming transition, hidden from screen readers and never in the way of a tap', async () => {
    const { FarmTransition, kindFor } = await import('../components/FarmTransition')
    expect([kindFor('/tonight'), kindFor('/setup'), kindFor('/score'), kindFor('/night/2026-01-10'), kindFor('/about')]).toEqual(['sickle', 'plough', 'sheaf', 'sheaf', 'sprout'])
    render(
      <MemoryRouter initialEntries={['/tonight']}>
        <FarmTransition />
      </MemoryRouter>,
    )
    const layer = screen.getByTestId('farm-transition')
    expect(layer.getAttribute('aria-hidden')).toBe('true')
    expect(layer.className).toContain('pointer-events-none')
    const panel = layer.firstElementChild as HTMLElement
    expect(panel.dataset.kind).toBe('sickle')
    fireEvent.animationEnd(panel)
    fireEvent(panel, new Event('webkitAnimationEnd', { bubbles: true })) // the name React listens for in jsdom
    expect(screen.queryByTestId('farm-transition')).toBeNull() // gone once it has played
  })
})
