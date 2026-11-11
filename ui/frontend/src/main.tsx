import { lazy, StrictMode, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Layout, Loading } from '@/components/Layout'
import { TooltipProvider } from '@/components/ui/tooltip'
import { PresentProvider } from '@/lib/present'
import { ThemeProvider } from '@/lib/theme'
import './index.css'

// One chunk per screen: the charts (Recharts) only load on the screens that use them.
const Overview = lazy(() => import('@/pages/Overview'))
const LiveRun = lazy(() => import('@/pages/LiveRun'))
const Compare = lazy(() => import('@/pages/Compare'))
const MemoryExplorer = lazy(() => import('@/pages/MemoryExplorer'))
const Results = lazy(() => import('@/pages/Results'))
const Glossary = lazy(() => import('@/pages/Glossary'))

const page = (el: React.ReactNode) => <Suspense fallback={<Loading />}>{el}</Suspense>

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ThemeProvider>
      <PresentProvider>
      <TooltipProvider delayDuration={200}>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={page(<Overview />)} />
              <Route path="run" element={page(<LiveRun />)} />
              <Route path="compare" element={page(<Compare />)} />
              <Route path="memory" element={page(<MemoryExplorer />)} />
              <Route path="results" element={page(<Results />)} />
              <Route path="glossary" element={page(<Glossary />)} />
            </Route>
          </Routes>
        </BrowserRouter>
      </TooltipProvider>
      </PresentProvider>
    </ThemeProvider>
  </StrictMode>,
)
