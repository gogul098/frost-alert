import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { TonightView } from '../components/TonightCard'
import type { Tonight } from '../types'
import { contractTonight } from './fixtures'

function show(t: Tonight, extra: Partial<Parameters<typeof TonightView>[0]> = {}) {
  return render(
    <MemoryRouter>
      <TonightView data={t} {...extra} />
    </MemoryRouter>,
  )
}

function variant(fn: (t: Tonight) => void): Tonight {
  const t = contractTonight()
  fn(t)
  return t
}

describe('the card in each state', () => {
  it('red: band word, chance, the action and its time', () => {
    show(contractTonight())
    expect(screen.getByText('High frost risk')).toBeTruthy()
    expect(screen.getByRole('article', { name: 'High frost risk, 71% frost risk' })).toBeTruthy()
    expect(screen.getByText('Move your next potato watering to this evening and keep it light')).toBeTruthy()
    expect(screen.getByText(/Before 8 PM/)).toBeTruthy()
    expect(screen.getByRole('button', { name: /Play the voice note/ })).toBeTruthy()
  })

  it('amber: cover and check, never water', () => {
    show(
      variant((t) => {
        Object.assign(t.alert!, { band: 'amber', chancePct: 34, frostProb: 0.34, actionCode: 'COVER_AND_CHECK' })
      }),
    )
    expect(screen.getByText('Some frost risk')).toBeTruthy()
    expect(screen.getByText('Cover and check the crop')).toBeTruthy()
  })

  it('green: nothing to do tonight, no time chip', () => {
    show(
      variant((t) => {
        Object.assign(t.alert!, { band: 'green', chancePct: 3, frostProb: 0.03, actionCode: 'NO_ACTION', doBy: null })
      }),
    )
    expect(screen.getByText('Low frost risk')).toBeTruthy()
    expect(screen.getByText('Nothing to do tonight')).toBeTruthy()
    expect(screen.queryByText(/Before \d/)).toBeNull()
  })

  it('pending: the call is being made', () => {
    show(variant((t) => Object.assign(t, { status: 'pending', alert: null })))
    expect(screen.getByText(/call is being made/)).toBeTruthy()
  })

  it('no_run: not out yet, and when it comes', () => {
    show(variant((t) => Object.assign(t, { status: 'no_run', alert: null })))
    expect(screen.getByText(/not out yet/)).toBeTruthy()
    expect(screen.getByText(/4:30 PM India time/)).toBeTruthy()
  })

  it('no audio: no play button, the subtitle stays', () => {
    show(variant((t) => (t.alert!.audioUrl = null)))
    expect(screen.queryByRole('button', { name: /Play the voice note/ })).toBeNull()
    expect(screen.getByText(/voice note is not available/)).toBeTruthy()
    expect(screen.getByText(/Frost chance tonight is 71%/)).toBeTruthy()
  })
})

describe('morning state', () => {
  it('asks "Did frost hit your field?" on a replayed night', () => {
    show(contractTonight())
    expect(screen.getByText('Did frost hit your field?')).toBeTruthy()
    for (const b of ['Yes', 'No', 'Not sure']) expect(screen.getByRole('button', { name: b })).toBeTruthy()
  })

  it('does not ask on a live evening before morning', () => {
    const now = new Date('2026-12-18T13:00:00Z') // 18:30 IST
    show(variant((t) => Object.assign(t, { mode: 'live', date: '2026-12-18' })), { now })
    expect(screen.queryByText('Did frost hit your field?')).toBeNull()
  })

  it('answered: shows the station line and the link to the public score', () => {
    show(variant((t) => (t.report = { frostSeen: 'yes', area: null })))
    expect(screen.getByText(/You said/)).toBeTruthy()
    const line = screen.getByText(/Station:/).closest('p')!
    expect(line.textContent).toMatch(/1\.4\s°C/)
    expect(line.textContent).toContain('We said 71%')
    expect(screen.getByRole('link', { name: /public score/ }).getAttribute('href')).toContain('/score')
  })

  it('a tap sends the answer and then shows it', async () => {
    const onAnswer = vi.fn(() => Promise.resolve())
    show(contractTonight(), { onAnswer })
    fireEvent.click(screen.getByRole('button', { name: 'Yes' }))
    await waitFor(() => expect(screen.getByText(/You said/)).toBeTruthy())
    expect(onAnswer).toHaveBeenCalledWith('yes')
  })

  it('a failed tap keeps the question and offers a retry', async () => {
    const onAnswer = vi.fn(() => Promise.reject(new Error('down')))
    show(contractTonight(), { onAnswer })
    fireEvent.click(screen.getByRole('button', { name: 'No' }))
    await waitFor(() => expect(screen.getByText(/did not reach us/)).toBeTruthy())
    expect(screen.getByRole('button', { name: /Try again/ })).toBeTruthy()
  })
})
