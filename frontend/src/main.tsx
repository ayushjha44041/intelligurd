import '@fontsource-variable/inter'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import App from './App'
import './index.css'
import { useAuth } from './lib/store'

const queryClient = new QueryClient()

// Cached data must never carry over from one signed-in user to the next.
useAuth.subscribe((state, previous) => {
  if (state.user?.id !== previous.user?.id) queryClient.removeQueries()
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
