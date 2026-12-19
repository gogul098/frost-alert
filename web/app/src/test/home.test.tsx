import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { HomePage } from '../pages/HomePage'

afterEach(() => vi.unstubAllEnvs())

describe('the home page', () => {
  it('lists what the app does and opens tonight’s card', () => {
    render(<MemoryRouter><HomePage /></MemoryRouter>)
    expect(screen.getByRole('heading', { level: 1 }).textContent).toMatch(/frost risk before dark/)
    expect(screen.getAllByRole('listitem')).toHaveLength(7)
    expect(screen.getByRole('link', { name: /Open tonight/ }).getAttribute('href')).toBe('/')
    expect(screen.queryByTestId('home-apk')).toBeNull()
  })
  it('offers the Android app only when the build knows where the APK is', () => {
    vi.stubEnv('VITE_APK_URL', './frost-alert.apk')
    render(<MemoryRouter><HomePage /></MemoryRouter>)
    const a = screen.getByTestId('home-apk')
    expect(a.getAttribute('href')).toBe('./frost-alert.apk')
    expect(a.hasAttribute('download')).toBe(true)
  })
})
