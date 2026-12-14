import { z } from "zod"
import { api } from "../../services/http"

const uuid = z.guid()
export const resourceOption = z.object({
  id: uuid,
  name: z.string().optional(),
  position: z.number().optional(),
  code: z.string().optional(),
  program_id: uuid.optional(),
  period_id: uuid.optional(),
  level_id: uuid.optional(),
  status: z.string().optional(),
  starts_on: z.iso.date().optional(),
  ends_on: z.iso.date().optional(),
  offering_id: uuid.optional(),
  program_subject_id: uuid.optional(),
  subject_id: uuid.optional(),
  group_id: uuid.optional(),
  section_id: uuid.optional(),
  organization_mode: z.string().nullish(),
  allow_direct_enrollment: z.boolean().optional(),
})
export const teachingOption = z.object({
  id: uuid,
  label: z.string(),
  program_id: uuid,
  level_id: uuid.nullable(),
})
export const teacherOption = z.object({ id: uuid, label: z.string() })
export const classroomResult = z.object({
  group_id: uuid,
  assignment_id: uuid,
  version_id: uuid.nullable(),
  has_regulation: z.boolean().optional(),
})
export async function allOptions(
  institution: string,
  resource: string,
  token: string
) {
  const rows: z.infer<typeof resourceOption>[] = []
  for (;;) {
    const next = await api(
      `/institutions/${institution}/academic/${resource}?limit=100&offset=${rows.length}`,
      token,
      z.array(resourceOption)
    )
    rows.push(...next)
    if (next.length < 100) return rows
  }
}
