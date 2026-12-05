import { Toaster } from "sonner"
import { BrowserRouter } from "react-router-dom"
import { NuqsAdapter } from "nuqs/adapters/react-router/v7"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { useTheme } from "./components/theme-provider"
import { AuthProvider } from "./features/auth/provider"
import { AppRoutes } from "./routes/AppRoutes"

const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 30_000 } } })

export function App() {
  const { theme } = useTheme()
  return (
    <QueryClientProvider client={client}>
      <AuthProvider>
        <BrowserRouter>
          <NuqsAdapter>
            <AppRoutes />
            <Toaster position="bottom-right" theme={theme} />
          </NuqsAdapter>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  )
}
