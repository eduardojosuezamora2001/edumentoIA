import { cleanup, render, screen } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { afterEach, expect, test, vi } from "vitest"
import { AuthProvider, useAuth } from "./provider"

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function CurrentIdentity() {
  const { session, loading } = useAuth()
  return <span>{loading ? "loading" : (session?.user.id ?? "anonymous")}</span>
}

test("restores identity on mount using the server cookie and clears private queries on logout", async () => {
  const id = "a90f94a4-3762-47a9-a893-b9f45b2b8b20"
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(Response.json({ user: { id, email: null } }))
    .mockResolvedValueOnce(new Response(null, { status: 401 }))
  vi.stubGlobal("fetch", fetchMock)
  const client = new QueryClient()
  render(
    <QueryClientProvider client={client}>
      <AuthProvider><CurrentIdentity /></AuthProvider>
    </QueryClientProvider>
  )
  await screen.findByText(id)
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining("/auth/session"),
    expect.objectContaining({ credentials: "include" })
  )
  client.setQueryData(["private"], "private data")
  window.dispatchEvent(new Event("edumentor:session-changed"))
  await screen.findByText("anonymous")
  expect(client.getQueryData(["private"])).toBeUndefined()
})
