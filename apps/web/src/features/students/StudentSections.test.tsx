import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { StudentSections } from "./StudentSections"

const id = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const from = "c2df1ad8-8e6b-48c3-a38c-6178e60daf71"
const target = "c2df1ad8-8e6b-48c3-a38c-6178e60daf72"
const elective = "c2df1ad8-8e6b-48c3-a38c-6178e60daf73"
const required = "c2df1ad8-8e6b-48c3-a38c-6178e60daf74"

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test("previews and confirms transfer with the selected elective and exemption", async () => {
  await i18n.changeLanguage("en")
  const requests: Record<string, unknown>[] = []
  const membership = {
    id, section_id: from, period_id: id, reason: "Initial enrollment",
    started_at: "2027-02-01T00:00:00Z", ended_at: null,
  }
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
    let data: unknown = []
    if (url.includes("/academic/sections?"))
      data = [{ id: from, code: "A", name: "Section A", period_id: id },
        { id: target, code: "B", name: "Section B", period_id: id }]
    else if (url.includes("/academic/section-groups?"))
      data = [{ group_id: elective, required: false }, { group_id: required, required: true }]
    else if (url.endsWith("/transfer/preview"))
      data = { kept: [], closed: [required], added: [elective], conflicts: [] }
    else if (url.endsWith("/transfer"))
      data = { ...membership, section_id: target, reason: "Schedule adjustment" }
    else if (url.endsWith("/sections"))
      data = [membership]
    if (init.method === "POST")
      requests.push(JSON.parse(String(init.body)))
    return { ok: true, json: async () => data }
  }))
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <StudentSections institution={id} record={id} token="test-session" groups={[
        { id: elective, institution_id: id, code: "ELECTIVE" },
        { id: required, institution_id: id, code: "REQUIRED" },
      ]} />
    </QueryClientProvider>
  )
  await screen.findByRole("option", { name: /Section B/ })
  fireEvent.change(screen.getByRole("combobox"), { target: { value: target } })
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "Schedule adjustment" } })
  fireEvent.click(await screen.findByRole("checkbox", { name: "Include elective group ELECTIVE" }))
  fireEvent.click(screen.getByRole("checkbox", { name: "Exclude required group REQUIRED" }))
  fireEvent.click(screen.getByRole("button", { name: "Preview transfer" }))
  expect(await screen.findByText(/Groups retained: 0/)).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: "Confirm transfer" }))
  expect(await screen.findByText("Section saved.")).toBeTruthy()
  expect(requests).toEqual(Array(2).fill({
    section_id: target, previous_id: id, reason: "Schedule adjustment",
    optional_groups: [elective], excluded_groups: [required],
  }))
})
