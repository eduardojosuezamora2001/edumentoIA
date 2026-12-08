import { z } from "zod"
import { authenticatedFetch } from "./authenticated-fetch"

export class ApiError extends Error {
  status: number
  detail?: string
  validationFields: readonly string[]
  constructor(status: number, detail?: string, validationFields: readonly string[] = []) {
    super(`HTTP ${status}`)
    this.status = status
    this.detail = detail
    this.validationFields = validationFields
  }
}

export async function api<T>(path: string, userId: string, schema: z.ZodType<T>, init?: RequestInit, onHeaders?: (headers: Headers) => void): Promise<T> {
  const response = await authenticatedFetch(path, userId, {
    ...init,
    headers: { ...(init?.body ? { "Content-Type": "application/json" } : {}), ...init?.headers },
  })

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = typeof body?.detail === "string" ? body.detail : undefined
    const issues = z.array(z.object({ loc: z.tuple([z.literal("body"), z.string()]) }))
      .safeParse(body?.detail)
    throw new ApiError(response.status, detail, issues.success ? issues.data.map(issue => issue.loc[1]) : [])
  }
  onHeaders?.(response.headers)
  if (response.status === 204) return schema.parse(undefined)
  return schema.parse(await response.json())
}
