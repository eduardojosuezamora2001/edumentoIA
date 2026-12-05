import { z } from "zod"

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
