import { StrictMode, useLayoutEffect } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Route, Routes, useLocation } from 'react-router-dom'
import './styles.css'
import { Layout } from './components/Layout'
import { Landing } from './pages/Landing'
import { Dashboard } from './pages/Dashboard'
import { Travel } from './pages/Travel'
import { Assistant } from './pages/Assistant'
import { AnalyticsPage } from './pages/Analytics'
import { ForecastPage } from './pages/Forecast'
import { RouteRiskPage } from './pages/RouteRisk'

function ScrollToTop() {
  const { pathname } = useLocation()
  useLayoutEffect(() => { window.scrollTo(0, 0) }, [pathname])
  return null
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <ScrollToTop />
      <Routes>
        <Route index element={<Landing />} />
        <Route element={<Layout />}>
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="route-planner" element={<Travel key="plan" />} />
          <Route path="risk-analysis" element={<Travel key="risk" risk />} />
          <Route path="assistant" element={<Assistant />} />
          <Route path="analytics" element={<AnalyticsPage />} />
          <Route path="weather" element={<ForecastPage />} />
          <Route path="route-risk" element={<RouteRiskPage />} />
        </Route>
        <Route path="*" element={<main className="not-found"><h1>Page not found</h1><Link className="button primary" to="/">Return home</Link></main>} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
