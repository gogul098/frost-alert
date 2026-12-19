import { act, fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { WinterStrip } from '../components/WinterStrip'
import { buildCells } from '../lib/season'
import { modelSeasons } from './fixtures'

const season = () => modelSeasons().find((s) => s.town === 'hisar' && s.winter === '2022-23')!

describe('winter strip', () => {
  it('draws one square per real row with outcome marks, and opens an evening on click', () => {
    const s = season()
    const onOpen = vi.fn()
    const { container } = render(<WinterStrip cells={buildCells(s.nights)} onOpen={onOpen} placeLabel="Hisar" thresholdC={s.thresholdC} />)
    const squares = container.querySelectorAll('button.sq')
    expect(squares.length).toBe(s.nights.length)
    expect(container.querySelectorAll('button.sq[data-mark="ring"]').length).toBe(s.summary.amberOrRed.misses)
    expect(container.querySelectorAll('button.sq[data-mark="solid"]').length).toBe(s.summary.amberOrRed.hits)
    expect(container.querySelectorAll('button.sq[data-mark="hollow"]').length).toBe(s.summary.amberOrRed.falseAlarms)
    fireEvent.click(squares[10])
    expect(onOpen).toHaveBeenCalledWith(s.nights[10].date)
  })

  it('plays: counters start at zero and end at the winter totals', () => {
    vi.useFakeTimers()
    const s = season()
    const { container } = render(<WinterStrip cells={buildCells(s.nights)} onOpen={() => {}} placeLabel="Hisar" thresholdC={s.thresholdC} />)
    fireEvent.click(screen.getByRole('button', { name: /Play the winter/ }))
    expect(screen.getByText(/Evening 1 of/)).toBeTruthy()
    act(() => {
      vi.advanceTimersByTime(20_000)
    })
    expect(screen.getByRole('button', { name: /Play again/ })).toBeTruthy()
    // The tile, not the 2 × 2 key under the grid (which also says "Missed").
    const missed = container.querySelector('[data-counter="Missed"]')!
    expect(missed.textContent).toContain(String(s.summary.amberOrRed.misses))
    vi.useRealTimers()
  })
})
