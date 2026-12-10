import { z } from "zod"
import { authenticatedFetch } from "./authenticated-fetch"

export class ApiError extends Error {
  status: number
  detail?: string
  validationFields: readonly string[]
  validationIssues: readonly { loc: (string | number)[]; type?: string }[]
  constructor(status: number, detail?: string, validationFields: readonly string[] = [],
    validationIssues: ApiError["validationIssues"] = []) {
    super(`HTTP ${status}`)
    this.status = status
    this.detail = detail
    this.validationFields = validationFields
    this.validationIssues = validationIssues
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
    const issues = z.array(z.object({
      loc: z.array(z.union([z.string(), z.number()])),
      type: z.string().optional(),
    })).safeParse(body?.detail)
    const paths = issues.data ?? []
    const fields = paths.flatMap(({ loc }) => loc[0] === "body" && loc.length === 2 && typeof loc[1] === "string" ? [loc[1]] : [])
    throw new ApiError(response.status, detail, fields, paths)
  }
  onHeaders?.(response.headers)
  if (response.status === 204) return schema.parse(undefined)
  return schema.parse(await response.json())
}
