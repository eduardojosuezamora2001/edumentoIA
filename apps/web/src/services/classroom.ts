import { queryOptions } from "@tanstack/react-query"
import { z } from "zod"
import { api } from "./http"

export const accessSchema = z.object({
  teacher: z.boolean(),
  subject_id: z.guid().optional(),
  code: z.string().optional(),
  subject_name: z.string().optional(),
  ai_available: z.boolean().default(false),
  storage_available: z.boolean().default(false),
})

export const mediaSchema = z.object({
  id: z.guid(), kind: z.enum(["image", "audio", "video"]), label: z.string(), play_limit: z.number(),
})
export type QuestionMedia = z.infer<typeof mediaSchema>

export const questionSchema = z.object({
  id: z.guid(),
  version: z.number(),
  content: z.object({
    kind: z.string(),
    media: z.array(mediaSchema).optional(),
    prompt: z.string(),
    options: z.array(z.object({ id: z.string(), text: z.string() })),
    expected: z.array(z.string()),
    pairs: z.record(z.string(), z.string()),
    matching_order: z.object({
      categories: z.array(z.string()),
      options: z.array(z.string()),
    }).nullish(),
    points: z.string(),
    difficulty: z.string(),
    subject_id: z.guid(),
    objectives: z.array(z.string()),
    feedback: z.string(),
    state: z.string(),
    generation_job_id: z.guid().nullable().optional(),
    generation_index: z.number().nullable().optional(),
  }),
})
export type Question = z.infer<typeof questionSchema>
export const activitySchema = z.object({
  id: z.guid(),
  group_id: z.guid(),
  status: z.string(),
  revision: z.number(),
  student_attempt: z.object({ number: z.number(), status: z.string() }).nullish(),
  student_grade: z.object({ earned_points: z.string(), total_points: z.string() }).nullish(),
  student_result: z.object({
    number: z.number(), earned_points: z.string(), total_points: z.string(),
  }).nullish(),
  content: z.object({
    title: z.string(),
    kind: z.string(),
    description: z.string(),
    instructions: z.string(),
    opens_at: z.string(),
    closes_at: z.string(),
    points: z.string(),
    duration_minutes: z.number(),
    max_attempts: z.number(),
    show_solutions_on_submit: z.boolean().optional(),
    submission_mode: z.string(),
    rubric: z.string(),
    resources: z.array(z.string()),
    questions: z
      .array(z.object({ question_id: z.guid(), points: z.string() }))
      .optional(),
  }),
})
export type Activity = z.infer<typeof activitySchema>
export const attemptSchema = z.object({
  id: z.guid(),
  status: z.string(),
  number: z.number(),
  revision: z.number(),
  server_time: z.string(),
  expires_at: z.string(),
  answers: z.record(
    z.string(),
    z.union([z.string(), z.array(z.string()), z.record(z.string(), z.string())])
  ),
  questions: z.array(
    z.object({
      id: z.guid(),
      points: z.string(),
      kind: z.string(),
      prompt: z.string(),
      options: z.array(z.object({ id: z.string(), text: z.string() })),
      media: z.array(mediaSchema).optional(),
      left: z.array(z.string()).optional(),
      right: z.array(z.string()).optional(),
    })
  ),
  solutions: z.record(z.string(), z.array(z.string())).nullish(),
  grades: z
    .record(
      z.string(),
      z.object({
        points: z.string().nullable(),
        feedback: z.string(),
        manual: z.boolean(),
      })
    )
    .nullable(),
})
export type Attempt = z.infer<typeof attemptSchema>
export const pathFor = (institution: string) => `/institutions/${institution}`
const activitySummary = z.object({ id: z.guid(), title: z.string(), kind: z.string(), status: z.string() })
export function classroomActivityOptions(institution: string, group: string, userId: string) {
  return queryOptions({
    queryKey: ["classroom", institution, group, "activity-list", userId],
    queryFn: ({ signal }) => api(
      `${pathFor(institution)}/classrooms/${group}/activity-summaries`,
      userId, z.array(activitySummary), { signal },
    ),
  })
}
export const send = <T>(
  path: string,
  token: string,
  schema: z.ZodType<T>,
  data?: unknown,
  method = "POST"
) =>
  api(path, token, schema, {
    method,
    ...(data !== undefined ? { body: JSON.stringify(data) } : {}),
  })
export const control =
  "min-h-11 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
export const panel =
  "flex flex-col gap-4 rounded-lg border border-border bg-card p-5"

const classroom = z.object({ id: z.guid(), code: z.string(), status: z.string().optional(), subject_name: z.string().optional(), subject_id: z.guid().optional(), teacher: z.boolean().optional(), level_id: z.guid().nullish(), level_name: z.string().nullish() })
export type ClassroomListItem = z.infer<typeof classroom>

export function classroomManagementOptions(institutionId: string, userId: string) {
  return queryOptions({
    queryKey: ["academic-access", institutionId, userId],
    queryFn: ({ signal }) => api(pathFor(institutionId) + "/academic/capabilities", userId,
      z.object({ manage: z.boolean(), my_groups: z.boolean() }), { signal }),
    retry: false,
  })
}

export function classroomOptions(institutionId: string, userId: string) {
  return queryOptions({
    queryKey: ["classrooms", institutionId, userId],
    queryFn: ({ signal }) => api(pathFor(institutionId) + "/classrooms", userId, z.array(classroom), { signal }),
  })
}
