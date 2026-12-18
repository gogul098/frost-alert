import { fireEvent, render, screen } from '@testing-library/react'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
import configSample from '@contracts/config.response.json'
import { TonightView } from '../components/TonightCard'
import { ConfigProvider } from '../lib/config'
import { S, actionFromHi, fmtDateHi, sentencesHi } from '../lib/strings'
import type { Config } from '../types'
import { clone, contractTonight } from './fixtures'

// The advisory service's own templates: the Hindi message on a card is built from these.
const T = JSON.parse(readFileSync(join(__dirname, '../../../../services/advisory/advisory/templates.json'), 'utf8'))
const heroHi = () =>
  [
    T.chance.hi.replace('{pct}', '89'),
    T.actions.potato.mid.WATER_TONIGHT.hi,
    T.doBy.WATER_TONIGHT.hi.replace('{time}', T.time.hi.replace('{period}', 'रात').replace('{hour}', '8')),
  ].join(' ')

beforeEach(() => localStorage.clear())

describe('Hindi strings', () => {
  it('every Hindi string is Devanagari, with no stray English words', () => {
    const allowed = /WhatsApp|Amazon|Bedrock|English|°C|\{[a-z]+\}/g
    for (const [key, pair] of Object.entries(S)) {
      if (key === 'langEn' || key === 'inEnglish') continue
      expect(pair.hi, key).toMatch(/[\u0900-\u097F]/)
      expect(pair.hi.replace(allowed, ''), key).not.toMatch(/[A-Za-z]/)
    }
  })

  it('cuts the action and the time out of the alert’s own Hindi message', () => {
    const r = actionFromHi(heroHi(), 'WATER_TONIGHT', true)!
    expect(r.action).toBe(sentencesHi(T.actions.potato.mid.WATER_TONIGHT.hi)[0])
    expect(r.doBy).toContain('8')
    const quiet = actionFromHi(`${T.chance.hi.replace('{pct}', '3')} ${T.actions.potato.mid.NO_ACTION.hi}`, 'NO_ACTION', false)!
    expect(quiet.action).toBe(sentencesHi(T.actions.potato.mid.NO_ACTION.hi).at(-1))
    expect(actionFromHi('<placeholder>', 'WATER_TONIGHT', true)).toBeNull()
  })

  it('dates in Hindi', () => {
    expect(fmtDateHi('2026-01-10', { year: true })).toBe('शनि, 10 जनवरी 2026')
  })
})

describe('Hindi-first card with a one-tap English switch', () => {
  function renderCard() {
    const cfg = clone<Config>(configSample)
    cfg.features.hindiFirst = true
    const t = contractTonight()
    t.alert!.text.hi = heroHi()
    t.alert!.actionCode = 'WATER_TONIGHT'
    t.alert!.crop = 'potato'
    return render(
      <ConfigProvider value={cfg}>
        <MemoryRouter>
          <TonightView data={t} />
        </MemoryRouter>
      </ConfigProvider>,
    )
  }

  it('opens in Hindi and keeps the English choice on this phone', () => {
    const first = renderCard()
    const action = sentencesHi(T.actions.potato.mid.WATER_TONIGHT.hi)[0]
    expect(screen.getByRole('heading', { name: action })).toBeTruthy()
    expect(screen.getByText('पाले का ज़्यादा खतरा')).toBeTruthy()
    expect(screen.getByText('क्या आपके खेत में पाला पड़ा?')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'English' }))
    expect(localStorage.getItem('frostAlert.lang')).toBe('en')
    expect(screen.getByRole('heading', { name: /^Move your next potato watering/ })).toBeTruthy()
    expect(screen.getByText('Did frost hit your field?')).toBeTruthy()

    first.unmount()
    renderCard()
    expect(screen.getByText('High frost risk')).toBeTruthy()
  })
})
