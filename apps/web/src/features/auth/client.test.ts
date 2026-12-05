import { afterEach, expect, test, vi } from "vitest"
import { browserAuth } from "../../services/auth"

afterEach(() => vi.unstubAllGlobals())

test("sends sign-in to FastAPI with browser credentials and CSRF header", async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }))
  vi.stubGlobal("fetch", fetchMock)
  await browserAuth.signInWithPassword({ email: "demo@example.test", password: "synthetic" })
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining("/auth/password"),
    expect.objectContaining({
      method: "POST",
      credentials: "include",
      headers: expect.objectContaining({ "X-EduMentor-Request": "1" }),
    })
  )
})
