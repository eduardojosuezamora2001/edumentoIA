import { z } from "zod"
import { api } from "./http"

export type EnrollmentStudent = {
  name: string
  identity_number: string
  birth_date: string
  section_id: string | null
  relationship?: string
}

export type EnrollmentRequest = {
  batch_id: string
  guardian?: { name: string; email: string; identity_number: string }
  adult_email?: string
  students: EnrollmentStudent[]
  verified: boolean
}

const result = z.object({ batch_id: z.guid(), email_status: z.enum(["sent", "failed", "unconfigured", "complete"]) })

export function submitEnrollment(institution: string, user: string, request: EnrollmentRequest) {
  return api(`/institutions/${institution}/in-person-enrollments`, user, result, {
    method: "POST", body: JSON.stringify(request),
  })
}

export function resendEnrollment(institution: string, user: string, batch: string) {
  return api(`/institutions/${institution}/in-person-enrollments/${batch}/resend`, user, result, { method: "POST" })
}
