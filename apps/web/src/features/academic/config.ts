import { z } from "zod"

export const resources = [
  "campuses",
  "programs",
  "cycles",
  "levels",
  "sections",
  "subjects",
  "program-subjects",
  "periods",
  "offerings",
  "groups",
  "section-groups",
  "teaching-assignments",
] as const
export type Resource = (typeof resources)[number]
export const isResource = (value: string | undefined): value is Resource =>
  resources.some((resource) => resource === value)

const uuid = z.guid()
const optionalUuid = uuid.nullable()
const yesNo = z.enum(["true", "false"]).transform((value) => value === "true")
const code = z.string().trim().min(1).max(40)
const name = z.string().trim().min(2).max(200)
const state = <T extends readonly [string, ...string[]]>(values: T) =>
  z.enum(values)

export const inputSchemas: Record<Resource, z.ZodType<unknown>> = {
  campuses: z.object({
    code,
    name,
    status: state(["active", "unavailable", "archived"]),
  }),
  programs: z.object({
    code,
    name,
    description: z.string().max(2000),
    kind: state(["formal", "independent"]),
    modality: z.string().trim().min(2).max(80),
    organization_mode: state(["section_based", "course_based", "hybrid"]).nullable(),
    allow_direct_enrollment: yesNo,
    duration_unit: state(["period", "week", "hour"]),
    duration_value: z.number().int().positive(),
    status: state(["draft", "active", "archived"]),
  }),
  cycles: z.object({
    program_id: uuid,
    name: z.string().trim().min(2).max(160),
    position: z.number().int().positive(),
  }),
  levels: z.object({
    program_id: uuid,
    cycle_id: optionalUuid,
    name: z.string().trim().min(2).max(160),
    position: z.number().int().positive(),
  }),
  subjects: z.object({ code, name, status: state(["active", "archived"]) }),
  "program-subjects": z.object({
    program_id: uuid,
    level_id: optionalUuid,
    subject_id: uuid,
  }),
  periods: z
    .object({
      program_id: uuid,
      name: z.string().trim().min(2).max(160),
      starts_on: z.iso.date(),
      ends_on: z.iso.date(),
      status: state(["planned", "active", "closed"]),
    })
    .refine((data) => data.ends_on > data.starts_on, {
      message: "dateOrder",
      path: ["ends_on"],
    }),
  offerings: z.object({
    program_subject_id: uuid,
    period_id: uuid,
    status: state(["planned", "active", "closed"]),
  }),
  groups: z.object({
    offering_id: uuid,
    campus_id: uuid,
    code,
    capacity: z.number().int().positive(),
    status: state(["planned", "active", "closed"]),
  }),
  sections: z.object({
    program_id: uuid,
    period_id: uuid,
    level_id: uuid,
    code,
    name: z.string().trim().min(2).max(160),
    status: state(["active", "archived"]),
  }),
  "section-groups": z.object({
    section_id: uuid,
    group_id: uuid,
    required: yesNo,
  }),
  "teaching-assignments": z.object({ group_id: uuid, membership_id: uuid }),
}

type Field = {
  key: string
  kind?: "number" | "date"
  options?: readonly string[]
  reference?: Resource | "staff"
  optional?: boolean
}
export const fields: Record<Resource, Field[]> = {
  campuses: [
    { key: "code" },
    { key: "name" },
    { key: "status", options: ["active", "unavailable", "archived"] },
  ],
  programs: [
    { key: "code" },
    { key: "name" },
    { key: "description" },
    { key: "kind", options: ["formal", "independent"] },
    { key: "modality" },
    { key: "organization_mode", options: ["section_based", "course_based", "hybrid"], optional: true },
    { key: "allow_direct_enrollment", options: ["false", "true"] },
    { key: "duration_unit", options: ["period", "week", "hour"] },
    { key: "duration_value", kind: "number" },
    { key: "status", options: ["draft", "active", "archived"] },
  ],
  cycles: [
    { key: "program_id", reference: "programs" },
    { key: "name" },
    { key: "position", kind: "number" },
  ],
  levels: [
    { key: "program_id", reference: "programs" },
    { key: "name" },
    { key: "position", kind: "number" },
    { key: "cycle_id", reference: "cycles", optional: true },
  ],
  subjects: [
    { key: "code" },
    { key: "name" },
    { key: "status", options: ["active", "archived"] },
  ],
  "program-subjects": [
    { key: "program_id", reference: "programs" },
    { key: "level_id", reference: "levels", optional: true },
    { key: "subject_id", reference: "subjects" },
  ],
  periods: [
    { key: "program_id", reference: "programs" },
    { key: "name" },
    { key: "starts_on", kind: "date" },
    { key: "ends_on", kind: "date" },
    { key: "status", options: ["planned", "active", "closed"] },
  ],
  offerings: [
    { key: "program_subject_id", reference: "program-subjects" },
    { key: "period_id", reference: "periods" },
    { key: "status", options: ["planned", "active", "closed"] },
  ],
  groups: [
    { key: "offering_id", reference: "offerings" },
    { key: "campus_id", reference: "campuses" },
    { key: "code" },
    { key: "capacity", kind: "number" },
    { key: "status", options: ["planned", "active", "closed"] },
  ],
  sections: [
    { key: "code" },
    { key: "name" },
    { key: "program_id", reference: "programs" },
    { key: "period_id", reference: "periods" },
    { key: "level_id", reference: "levels" },
    { key: "status", options: ["active", "archived"] },
  ],
  "section-groups": [
    { key: "section_id", reference: "sections" },
    { key: "group_id", reference: "groups" },
    { key: "required", options: ["true", "false"] },
  ],
  "teaching-assignments": [
    { key: "group_id", reference: "groups" },
    { key: "membership_id", reference: "staff" },
  ],
}

export const recordSchema = z
  .object({ id: uuid, institution_id: uuid })
  .catchall(z.unknown())
export type AcademicRecord = z.infer<typeof recordSchema>
