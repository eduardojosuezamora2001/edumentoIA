import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { afterEach, beforeEach, expect, test, vi } from "vitest"
import { ThemeProvider } from "./components/theme-provider"
import { App } from "./App"
import i18n from "./i18n/config"

const { signInWithPassword } = vi.hoisted(() => ({
  signInWithPassword: vi.fn().mockResolvedValue({ error: null }),
}))
vi.mock("./features/auth/client", () => ({
  browserAuth: { signInWithPassword, signInWithOtp: vi.fn() },
}))
vi.mock("./features/auth/provider", () => ({
  AuthProvider: ({ children }: { children: React.ReactNode }) => children,
  useAuth: () => ({ session: null, loading: false }),
}))

beforeEach(async () => {
  window.history.pushState({}, "", "/admin")
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  await i18n.changeLanguage("es-CR")
  signInWithPassword.mockClear()
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("admin route signs in through Supabase password Auth without embedding credentials", async () => {
  render(<ThemeProvider><App/></ThemeProvider>)
  fireEvent.change(screen.getByLabelText("Correo electrónico"), { target: { value: "admin@example.test" } })
  fireEvent.change(screen.getByLabelText("Contraseña"), { target: { value: "temporary-test-password" } })
  fireEvent.click(screen.getByRole("button", { name: "Ingresar" }))
  await waitFor(() => expect(signInWithPassword).toHaveBeenCalledWith({ email: "admin@example.test", password: "temporary-test-password" }))
})

test("general sign-in offers password mode for demo accounts", async () => {
  window.history.pushState({}, "", "/")
  render(<ThemeProvider><App/></ThemeProvider>)
  fireEvent.change(screen.getByLabelText("Correo electrónico"), { target: { value: "authority-a@edumentor.example.test" } })
  fireEvent.click(screen.getByLabelText("Ingresar con contraseña"))
  fireEvent.change(screen.getByLabelText("Contraseña"), { target: { value: "temporary-test-password" } })
  fireEvent.click(screen.getByRole("button", { name: "Ingresar" }))
  await waitFor(() => expect(signInWithPassword).toHaveBeenCalledWith({ email: "authority-a@edumentor.example.test", password: "temporary-test-password" }))
})
