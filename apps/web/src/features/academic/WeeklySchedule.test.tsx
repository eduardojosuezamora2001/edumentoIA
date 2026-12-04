import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { WeeklySchedule } from "./WeeklySchedule"

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("blocks the same teacher in another section and assigns an available cell", async () => {
  await i18n.changeLanguage("en")
  const ids = Array.from({ length: 9 }, () => crypto.randomUUID())
  const slot = { start_minute: 480, end_minute: 525 }
  const teacher = { subject: "Mathematics", teacher: "Ana Martínez", membership_id: ids[0], starts_on: "2026-01-01", ends_on: "2026-12-31" }
  const occupancy = { ...slot, id: ids[7], assignment_id: ids[2], weekday: 0 }
  const sends: unknown[] = []
  vi.stubGlobal("fetch", vi.fn(async (_url: string, init?: RequestInit) => {
    if (init?.method === "POST") {
      const body = JSON.parse(String(init.body))
      sends.push(body)
      return Response.json({ ...body, id: ids[7] })
    }
    return Response.json({
      rows: [{ ...slot, id: ids[8], kind: "class" }],
      targets: [
        { ...teacher, id: ids[1], group_id: ids[3], code: "MAT-1", section_ids: [ids[5]], section_labels: ["10-1"] },
        { ...teacher, id: ids[2], group_id: ids[4], code: "MAT-2", section_ids: [ids[6]], section_labels: ["10-2"] },
      ],
      blocks: [occupancy],
    })
  }))
  render(<QueryClientProvider client={new QueryClient()}><WeeklySchedule institution={ids[0]} token="test" manage /></QueryClientProvider>)
  fireEvent.click(await screen.findByRole("button", { name: /Ana Martínez/ }))
  const busy = screen.getByRole("button", { name: "Monday, 08:00. Busy" }) as HTMLButtonElement
  expect(busy.disabled).toBe(true)
  fireEvent.click(busy)
  expect(sends).toHaveLength(0)
  fireEvent.click(screen.getByRole("button", { name: "Tuesday, 08:00. Available" }))
  await waitFor(() => expect(sends).toEqual([{ ...slot, weekday: 1, assignment_id: ids[1] }]))
  const source = screen.getByRole("button", { name: /Ana Martínez/ }) as HTMLButtonElement
  await waitFor(() => expect(source.disabled).toBe(false))
  const transfer = new Map<string, string>()
  const dataTransfer = { setData: (key: string, value: string) => transfer.set(key, value), getData: (key: string) => transfer.get(key) }
  fireEvent.dragStart(source, { dataTransfer })
  fireEvent.drop(busy.closest("td")!, { dataTransfer })
  expect(sends).toHaveLength(1)
  fireEvent.drop(screen.getByRole("button", { name: "Wednesday, 08:00. Available" }).closest("td")!, { dataTransfer })
  await waitFor(() => expect(sends[1]).toEqual({ ...slot, weekday: 2, assignment_id: ids[1] }))
})
