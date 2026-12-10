import type { ApiError } from "../../services/http"

const schoolDate = new Intl.DateTimeFormat("en-CA", {
  timeZone: "America/Costa_Rica", year: "numeric", month: "2-digit", day: "2-digit",
})

export function birthDateLimits(adult: boolean, now = new Date()) {
  const [year, month, day] = schoolDate.format(now).split("-").map(Number)
  function cutoff(age: number) {
    const lastDay = new Date(Date.UTC(year - age, month, 0)).getUTCDate()
    return new Date(Date.UTC(year - age, month - 1, Math.min(day, lastDay)))
  }
  const eighteenth = cutoff(18)
  if (adult) return { max: eighteenth.toISOString().slice(0, 10) }
  eighteenth.setUTCDate(eighteenth.getUTCDate() + 1)
  return { min: eighteenth.toISOString().slice(0, 10), max: cutoff(5).toISOString().slice(0, 10) }
}

export function birthDateError(adult: boolean) {
  return adult ? "admissionAdultAge" : "admissionMinorAge"
}

export function validateEnrollmentFields(form: HTMLFormElement, adult: boolean) {
  const errors: Record<string, string> = {}
  for (const field of Array.from(form.elements)) {
    if (!(field instanceof HTMLInputElement || field instanceof HTMLSelectElement) || !field.name || !field.willValidate) continue
    const { name, validity, type, value } = field
    if (validity.badInput) errors[name] = "admissionInvalidDate"
    else if (validity.valueMissing || (field.required && !value.trim())) {
      errors[name] = name === "verified" ? "admissionVerifyRequired" : "admissionRequired"
    }
    else if (validity.rangeUnderflow || validity.rangeOverflow) errors[name] = birthDateError(adult)
    else if (validity.typeMismatch && type === "email") errors[name] = "admissionInvalidEmail"
    else if (field instanceof HTMLInputElement && field.minLength > 0 && value.trim().length < field.minLength) {
      errors[name] = "admissionInvalidField"
    } else if (!validity.valid) errors[name] = "admissionInvalidField"
  }
  return errors
}

const studentFields: Record<string, string> = {
  name: "name", identity_number: "identity", birth_date: "birth", section_id: "section", relationship: "relationship",
}

export function enrollmentApiErrors(error: ApiError, students: string[]) {
  const errors: Record<string, string> = {}
  for (const { loc, type } of error.validationIssues) {
    const [source, scope, indexOrField, studentField] = loc
    if (source !== "body") continue
    let name: string | undefined
    if (scope === "students" && typeof indexOrField === "number" && typeof studentField === "string") {
      const student = students[indexOrField]
      if (student && Object.hasOwn(studentFields, studentField)) name = student + studentFields[studentField]
    } else if (scope === "guardian") {
      if (indexOrField === "name") name = "guardianName"
      if (indexOrField === "identity_number") name = "guardianIdentity"
      if (indexOrField === "email") name = "email"
    } else if (scope === "adult_email") name = "email"
    else if (scope === "verified") name = "verified"
    if (!name) continue

    if (type === "missing") errors[name] = "admissionRequired"
    else if (type === "enrollment_minor_age") errors[name] = birthDateError(false)
    else if (type === "enrollment_adult_age") errors[name] = birthDateError(true)
    else if (type === "enrollment_duplicate_identity") errors[name] = "admissionRepeatedId"
    else if (name === "verified") errors[name] = "admissionVerifyRequired"
    else if (name === "email") errors[name] = "admissionInvalidEmail"
    else if (name.endsWith("birth")) errors[name] = "admissionInvalidDate"
    else if (name.endsWith("section")) errors[name] = "admissionSectionError"
    else if (name.endsWith("identity") || name === "guardianIdentity") errors[name] = "admissionInvalidId"
    else errors[name] = "admissionInvalidField"
  }
  return errors
}
