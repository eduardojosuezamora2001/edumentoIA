import { z } from "zod"
import { api } from "./http"

export const root = (institution: string) =>
  `/institutions/${institution}/curriculum`
export const input =
  "min-h-11 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
export const panel =
  "flex flex-col gap-4 rounded-lg border border-border bg-card p-5"
export const itemSchema = z.object({
  kind: z.enum([
    "objective",
    "competency",
    "content",
    "indicator",
    "unit",
    "outcome",
    "other",
  ]),
  label: z.string(),
  chunk_id: z.guid(),
  quote: z.string(),
})
export const versionSchema = z.object({
  id: z.guid(),
  document_id: z.guid(),
  number: z.number(),
  revision: z.number(),
  status: z.string(),
  pages: z.number(),
  proposal: z.object({ items: z.array(itemSchema).default([]) }),
  review_allowed: z.boolean().optional(),
  scope_review_allowed: z.boolean().optional(),
  job: z
    .object({
      status: z.string(),
      progress: z.number(),
      error_code: z.string().nullable(),
      attempts: z.number(),
      processing_mode: z.string().optional(),
      metrics: z.object({
        scope_review: z.object({
          chunks: z.number(),
          hints: z.array(z.object({
            chunk_id: z.guid(), page: z.number(), section: z.string(),
            state: z.enum(["pending_review", "unknown"]),
          })),
        }).optional(),
      }).optional(),
    })
    .nullable()
    .optional(),
})
export type Version = z.infer<typeof versionSchema>
export const citationSchema = z.object({
  chunk_id: z.guid(),
  version_id: z.guid(),
  page: z.number(),
  section: z.string(),
  quote: z.string(),
  document_title: z.string().optional(),
  version_number: z.number().nullable().optional(),
})
export const answerSchema = z.object({
  supported: z.boolean(),
  answer: z.string(),
  citations: z.array(citationSchema),
  conversation_id: z.guid().optional(),
  kind: z.string(),
})
export type Answer = z.infer<typeof answerSchema>
export const docSchema = z.object({
  id: z.guid(),
  title: z.string(),
  scope: z.string(),
  provenance: z.string(),
  license: z.string(),
})
export const referenceSchema = z.object({
  edition_id: z.guid(),
  edition_number: z.number(),
  kind: z.enum(["curriculum", "institutional_plan"]),
  version_id: z.guid(),
  version_number: z.number(),
  document_title: z.string(),
  provenance: z.string(),
  license: z.string(),
})

export function groupReferences(institution: string, group: string, token: string) {
  return api(`${root(institution)}/groups/${group}/references`, token, z.array(referenceSchema))
}
export const send = <T>(
  path: string,
  token: string,
  schema: z.ZodType<T>,
  body?: unknown,
  method = "POST"
) =>
  api(path, token, schema, {
    method,
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  })

export async function openSource(
  institution: string,
  token: string,
  version: string,
  page = 1
) {
  const result = await api(
    `${root(institution)}/versions/${version}/source`,
    token,
    z.object({ url: z.url() })
  )
  window.open(`${result.url}#page=${page}`, "_blank", "noopener,noreferrer")
}

export function officialReferenceUrl(reference?: string) {
  const result = z.url({ protocol: /^https?$/ }).safeParse(reference?.trim())
  return result.success ? result.data : undefined
}

export async function downloadClassroomPlanning(path: string, token: string, name: string) {
  const result = await api(`${path}/source`, token, z.object({ url: z.url() }))
  const url = new URL(result.url)
  const filename = name.replace(/[^\p{L}\p{N}._-]/gu, "-")
  url.searchParams.set("download", `${filename}.pdf`)
  const link = document.createElement("a")
  link.href = url.href
  link.rel = "noreferrer"
  document.body.append(link)
  link.click()
  link.remove()
}
