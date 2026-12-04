import { z } from "zod"

import { authenticatedFetch } from "../auth/fetch"

const uuid = z.guid()
export const institutionSchema = z.object({ id: uuid, name: z.string(), status: z.string(), governing_organization_id: uuid })
export const staffSchema = z.object({
  id: uuid, user_id: uuid, status: z.string(), email: z.string().nullish(), display_name: z.string().nullish(),
  roles: z.array(z.string()).default([]),
  can_suspend: z.boolean().default(false), can_reactivate: z.boolean().default(false), can_revoke: z.boolean().default(false),
})
export const requestSchema = z.object({ id: uuid, status: z.string(), proposed_name: z.string(), organization_type: z.string(), evidence_ref: z.string(), requester_id: uuid })
export const institutionInput = z.object({ name: z.string().trim().min(2).max(200), institution_type: z.string().trim().min(2).max(80), official_code: z.string().trim().max(80).optional(), jurisdiction: z.string().trim().max(100).optional() })
export type Institution = z.infer<typeof institutionSchema>

export class ApiError extends Error {
  status: number
  detail?: string
  constructor(status: number, detail?: string) {
    super(`HTTP ${status}`)
    this.status = status
    this.detail = detail
  }
}

export async function api<T>(path: string, userId: string, schema: z.ZodType<T>, init?: RequestInit): Promise<T> {
  const response = await authenticatedFetch(path, userId, {
    ...init,
    headers: { ...(init?.body ? { "Content-Type": "application/json" } : {}), ...init?.headers },
  })

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = typeof body?.detail === "string" ? body.detail : undefined
    throw new ApiError(response.status, detail)
  }
  if (response.status === 204) return schema.parse(undefined)
  return schema.parse(await response.json())
}
