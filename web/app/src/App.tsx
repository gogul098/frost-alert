import { Component, Suspense, lazy, useEffect, type ReactNode } from 'react'
import { HashRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { clearCache, getConfig } from './api'
import { BrandMark } from './components/Icons'
import { Layout } from './components/Layout'
import { RetryLine } from './components/ui'
import { ConfigProvider } from './lib/config'
import './lib/install' // listens for the browser's "can be installed" event from the first moment
import { useAsync } from './lib/useAsync'
import { NightPage } from './pages/NightPage'
import { ScorePage } from './pages/ScorePage'
import { TonightPage } from './pages/TonightPage'

// Capture-only routes and About load on demand, so the phone's first screen stays small.
const HomePage = lazy(() => import('./pages/HomePage').then((m) => ({ default: m.HomePage })))
const SetupPage = lazy(() => import('./pages/SetupPage').then((m) => ({ default: m.SetupPage })))
const GoPage = lazy(() => import('./pages/GoPage').then((m) => ({ default: m.GoPage })))
const AboutPage = lazy(() => import('./pages/AboutPage').then((m) => ({ default: m.AboutPage })))
const DiagramPage = lazy(() => import('./pages/AboutPage').then((m) => ({ default: m.DiagramPage })))
const WallPage = lazy(() => import('./pages/WallPages').then((m) => ({ default: m.WallPage })))
const PullbackPage = lazy(() => import('./pages/WallPages').then((m) => ({ default: m.PullbackPage })))

function ScrollToTop() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])
  return null
}

function Splash({ children }: { children?: ReactNode }) {
  return (
    <div className="mx-auto flex min-h-dvh max-w-[420px] flex-col items-center justify-center gap-4 bg-mustard px-6 text-center lg:max-w-none">
      <BrandMark size={84} />
      <p className="text-h1 font-bold">Frost Alert</p>
      <p className="text-base text-ink">One call at dusk. Scored every morning.</p>
      <div aria-hidden="true" className="flex items-end gap-3 pt-2">
        {[0, 1, 2, 3, 4].map((i) => (
          <svg key={i} className="sprout" style={{ animationDelay: `${i * 0.25}s` }} width="34" height="42" viewBox="0 0 24 30" fill="#2FA36B" stroke="#111111" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 30V14" />
            <path d="M12 18c0-6-4-9-9-9 0 6 4 9 9 9Z" />
            <path d="M12 15c0-6 4-9 9-9 0 6-4 9-9 9Z" />
          </svg>
        ))}
      </div>
      {children}
    </div>
  )
}

class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    if (this.state.failed) {
      return (
        <Splash>
          <div className="w-full">
            <RetryLine message="Something went wrong on this screen." onRetry={() => window.location.reload()} />
          </div>
        </Splash>
      )
    }
    return this.props.children
  }
}

export default function App() {
  const cfg = useAsync(getConfig, 'config')
  if (!cfg.data) {
    return (
      <Splash>
        {cfg.error ? (
          <div className="w-full">
            <RetryLine
              message="Could not load the app’s settings. Check your connection."
              onRetry={() => {
                clearCache('config')
                cfg.reload()
              }}
            />
          </div>
        ) : (
          <p className="text-sm text-muted" role="status">
            Loading…
          </p>
        )}
      </Splash>
    )
  }
  return (
    <ErrorBoundary>
      <ConfigProvider value={cfg.data}>
        <HashRouter>
          <ScrollToTop />
          <Suspense fallback={<div className="min-h-dvh bg-page" aria-busy="true" />}>
          <Routes>
            <Route path="/diagram" element={<DiagramPage />} />
            <Route path="/go" element={<GoPage />} />
            <Route path="/wall" element={<WallPage />} />
            <Route path="/pullback" element={<PullbackPage />} />
            <Route
              path="*"
              element={
                <Layout>
                  <Routes>
                    {/* Home is the default address; tonight's card has its own. */}
                    <Route path="/" element={<HomePage />} />
                    <Route path="/tonight" element={<TonightPage />} />
                    <Route path="/night/:date" element={<NightPage />} />
                    <Route path="/score" element={<ScorePage />} />
                    <Route path="/setup" element={<SetupPage />} />
                    <Route path="/about" element={<AboutPage />} />
                    <Route path="/home" element={<Navigate to="/" replace />} />
                    <Route path="*" element={<Navigate to="/" replace />} />
                  </Routes>
                </Layout>
              }
            />
          </Routes>
          </Suspense>
        </HashRouter>
      </ConfigProvider>
    </ErrorBoundary>
  )
}
