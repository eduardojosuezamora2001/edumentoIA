import { describe, expect, it } from "vitest"
import { examPrintDocument } from "./examPrintDocument"

describe("exam print template", () => {
  it("escapes user text and groups the exam without printing answer keys", () => {
    const html = examPrintDocument({
      title: "<script>alert(1)</script>",
      duration: 45,
      points: "4",
      language: "es-CR",
      label: (key) => key,
      fields: {
        institution: "Centro & Escuela", teacher: "Docente", subject: "Español",
        level: "7.º", period: "2026", section: "7-A", date: "", objectives: "Comprensión",
        instructions: "Lee el examen.", resources: "Lápiz", rubric: "",
      },
      questions: [
        { id: "q1", kind: "single", prompt: "Primera", points: "1", options: [{ id: "a", text: "Opción" }] },
        { id: "q2", kind: "essay", prompt: "Desarrollo", points: "2", options: [] },
        { id: "q3", kind: "single", prompt: "Segunda", points: "1", options: [] },
      ],
    })
    expect(html).toContain("Centro &amp; Escuela")
    expect(html).not.toContain("<script>")
    expect(html).toContain("examGuardianSignature")
    expect(html).toContain("examTechnicalPart")
    expect(html).toContain("examEarnedPoints")
    expect(html).toContain("1. Primera")
    expect(html).toContain("2. Segunda")
    expect(html).toContain("3. Desarrollo")
    expect(html).not.toContain('checked')
  })
})
