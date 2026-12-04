import { z } from "zod"
import { api } from "../institutional/api"

const id = z.guid()
export const monitorSchema = z.object({
  activity_id: id,
  title: z.string(),
  server_time: z.string(),
  attempts: z.array(z.object({
    id, student_id: id, display_name: z.string().nullable(), status: z.string(),
    started_at: z.string(), expires_at: z.string(), remaining_seconds: z.number(),
    answered: z.number(), total_questions: z.number(),
    connectivity: z.enum(["online", "offline", "unknown"]),
    last_activity_at: z.string().nullable(), latest_signal: z.string().nullable(),
  })),
})
export type Monitor = z.infer<typeof monitorSchema>

export const eventSchema = z.object({
  id, attempt_id: id, kind: z.string(), source: z.enum(["browser", "server"]),
  observed_at: z.string(), metadata: z.record(z.string(), z.unknown()),
})
export type Event = z.infer<typeof eventSchema>
export const reviewSchema = z.object({
  id, attempt_id: id, event_id: id.nullable(), reviewer_id: id,
  classification: z.string(), observation: z.string(), created_at: z.string(),
})

export const analyticsSchema = z.object({
  group_id: id, subject_id: id, period_id: id, enrolled: z.number(),
  assessments: z.number(), students_with_attempts: z.number(),
  completed_attempts: z.number(), released_results: z.number(),
  average_released_percent: z.number().nullable(),
  result_distribution: z.record(z.string(), z.number()),
  activities_published: z.number(), submissions: z.number(),
  delivery_rate_percent: z.number().nullable(),
  attendance: z.record(z.string(), z.number()),
  monthly_released_average: z.array(z.object({ month: z.string(), average_percent: z.number(), count: z.number() })),
})

export const versionSchema = z.object({ id, title: z.string() })
export const coverageSchema = z.object({
  version_id: id, group_id: id, subject_id: id.nullable(),
  items: z.array(z.object({ index: z.number(), label: z.string(), kind: z.string(), planned_count: z.number(), activity_count: z.number(), worked: z.boolean() })),
  linked_activity_count: z.number(), unlinked_count: z.number(), note: z.string(),
})
export const linkSchema = z.object({ id, objective_index: z.number(), activity_id: id.nullable(), plan_id: id.nullable() })
export const planSchema = z.object({ id, group_id: id, revision: z.number(), status: z.string() })

export const recommendationSchema = z.object({
  id, group_id: id, version_id: id, status: z.string(), review_status: z.string(),
  error_code: z.string().nullable(),
  result: z.object({ suggestions: z.array(z.object({ objective_index: z.number(), kind: z.string(), title: z.string(), rationale: z.string(), proposed_action: z.string() })) }).partial(),
  created_at: z.string(), reviewed_at: z.string().nullable(), review_note: z.string().nullable(),
})
export type Recommendation = z.infer<typeof recommendationSchema>

export const usageSchema = z.object({
  since: z.string(), until: z.string(), provider_requests: z.number(),
  input_tokens: z.number(), output_tokens: z.number(), reserved_tokens: z.number(),
  quota_calls_today: z.number(), quota_call_limit: z.number(), quota_token_limit: z.number(),
  document_jobs: z.number(), document_failures: z.number(), generation_failures: z.number(),
  recommendation_failures: z.number(), document_processing_p95_seconds: z.number().nullable(),
  storage_bytes: z.number(), estimated_provider_cost_usd: z.number().nullable(),
  cost_basis: z.string(),
})

export const root = (institution: string) => `/institutions/${institution}`
export const read = <T>(path: string, token: string, schema: z.ZodType<T>) => api(path, token, schema)
export const write = <T>(path: string, token: string, schema: z.ZodType<T>, body: unknown) =>
  api(path, token, schema, { method: "POST", body: JSON.stringify(body) })
