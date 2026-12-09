import { z } from "zod"

export const catalogItem = z.object({
  id: z.guid(),
  name: z.string(),
  code: z.string(),
  kind: z.string(),
  cycle_code: z.string().nullish(),
  grade_position: z.number().int().nullish(),
})

export const catalogCycles = z.array(z.object({
  code: z.string(),
  grades: z.array(z.number().int().positive()),
}))

export const catalogSource = z.object({
  version_id: z.guid(),
  title: z.string(),
  number: z.number(),
})

export const catalogRegulation = z.object({
  id: z.guid(),
  title: z.string(),
  number: z.number(),
  level_position: z.number(),
  evidence_ref: z.string(),
  published_at: z.string(),
  index_status: z.enum(["deferred", "queued", "running", "ready", "needs_review", "failed"]),
})

export function planningIndexPending(status?: string) {
  return status === "queued" || status === "running"
}

export type CatalogItem = z.infer<typeof catalogItem>
export type CatalogCycles = z.infer<typeof catalogCycles>

export function scopeGrades(cycles: CatalogCycles, cycle?: string | null, grade?: number | null) {
  return grade == null ? (cycles.find((entry) => entry.code === cycle)?.grades ?? []) : [grade]
}

export const post = (body: unknown, method = "POST") => ({
  method,
  body: JSON.stringify(body),
})
