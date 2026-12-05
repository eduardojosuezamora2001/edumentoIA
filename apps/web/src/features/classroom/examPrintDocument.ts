import type { Attempt } from "../../services/classroom"
import { questionSection } from "./QuestionSections"

export type ExamPrintFields = {
  institution: string
  subject: string
  teacher: string
  period: string
  level: string
  section: string
  date: string
  objectives: string
  instructions: string
  resources: string
  rubric: string
}

const escaped: Record<string, string> = {
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}
const escape = (text: string) => text.replace(/[&<>"']/g, (character) => escaped[character]!)

export function examPrintDocument({
  title, duration, points, fields, questions, language, label,
}: {
  title: string
  duration: number
  points: string
  fields: ExamPrintFields
  questions: Attempt["questions"]
  language: string
  label: (key: string) => string
}) {
  const text = (key: string) => escape(label(key))
  const field = (key: string, value = "", wide = false) =>
    `<div class="field ${wide ? "wide" : ""}"><b>${text(key)}</b>${value ? `<span>${escape(value)}</span>` : '<span class="handwritten"></span>'}</div>`
  const paragraph = (key: string, value: string) => value.trim()
    ? `<h3>${text(key)}</h3><p>${escape(value)}</p>` : ""
  const groups = new Map<string, Attempt["questions"]>()
  for (const question of questions) {
    const kind = questionSection(question)
    const group = groups.get(kind) ?? []
    group.push(question)
    groups.set(kind, group)
  }
  let number = 0
  const sections = Array.from(groups, ([kind, group]) => `
    <section><h3 class="section-title">${text(kind)}</h3>
    ${group.map((question) => {
      const answers = kind === "matching"
        ? `<div class="matching"><div><b>${text("matchingCategories")}</b><ol>${(question.left ?? []).map((value) =>
          `<li><span class="blank"></span> ${escape(value)}</li>`).join("")}</ol></div>
          <div><b>${text("matchingOptions")}</b><ol type="A">${(question.right ?? []).map((value) =>
          `<li>${escape(value)}</li>`).join("")}</ol></div></div>`
        : kind === "short" || kind === "essay"
          ? `<div aria-hidden="true">${'<div class="writing-line"></div>'.repeat(kind === "short" ? 1 : 5)}</div>`
          : `<ul class="choices">${question.options.map(({ text }) =>
            `<li><span aria-hidden="true" class="mark"></span>${escape(text)}</li>`).join("")}</ul>`
      const media = question.media?.length
        ? `<p class="media">${text("examPrintMedia")}: ${question.media.map(({ label }) => escape(label)).join(", ")}</p>`
        : ""
      return `<article><h4>${++number}. ${escape(question.prompt)} <small>(${escape(question.points)} ${text("points").toLocaleLowerCase(language)})</small></h4>${media}${answers}</article>`
    }).join("")}</section>`).join("")
  return `<!doctype html><html lang="${escape(language)}"><head><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <title>${escape(title)}</title><style>
    @page { size: letter; margin: 16mm; }
    * { box-sizing: border-box; }
    body { margin: 0 auto; max-width: 8.5in; padding: clamp(12px, 4vw, 34px); font: 11pt/1.45 Arial, sans-serif; color: #17202b; background: #fff; overflow-wrap: anywhere; }
    header { text-align: center; margin-bottom: 14px; break-inside: avoid; }
    .institution { font-size: 16pt; font-weight: bold; text-transform: uppercase; margin-bottom: 14px; }
    h1 { margin: 0; padding: 9px 0; border-block: 1px solid #17202b; font-size: 15pt; line-height: 1.2; }
    h2 { font-size: 13pt; margin: 18px 0 8px; }
    h3 { font-size: 11pt; margin: 13px 0 4px; }
    h4 { font-size: 11pt; margin: 0 0 5px; white-space: pre-wrap; }
    h2, h3, h4 { break-after: avoid; }
    p { margin: 0 0 8px; white-space: pre-wrap; }
    small { white-space: nowrap; font-size: 9pt; font-weight: normal; }
    .part-title { background: #e0e9f6; border-bottom: 1px solid #8295b2; padding: 4px 8px; print-color-adjust: exact; }
    .admin { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 18px; padding-bottom: 8px; border-bottom: 1px solid #17202b; }
    .field { display: flex; gap: 8px; align-items: baseline; padding: 3px 0; break-inside: avoid; }
    .field b { font-size: 9pt; } .wide { grid-column: 1 / -1; }
    .handwritten { flex: 1; min-width: 24px; border-bottom: 1px solid #8295b2; height: 1em; }
    @media screen and (max-width: 440px) { .admin { grid-template-columns: 1fr; } }
    .section-title { border-top: 1px solid #8a93a0; padding-top: 8px; margin-top: 16px; }
    article { margin: 10px 0 16px; break-inside: avoid; }
    li { break-inside: avoid; }
    .choices { list-style: none; margin: 0; padding: 0; }
    .choices li { display: flex; align-items: baseline; gap: 8px; margin: 3px 0; }
    .mark { display: inline-block; border: 1px solid #17202b; width: 9px; height: 9px; flex: 0 0 9px; }
    .matching { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
    .matching ol { padding-left: 24px; margin: 4px 0; }
    .matching li { margin: 4px 0; }
    .blank { display: inline-block; border-bottom: 1px solid #17202b; width: 20px; }
    .writing-line { height: 23px; border-bottom: 1px solid #8a93a0; }
    .media { font-size: 9pt; }
    @media print { body { max-width: none; padding: 0; } }
    </style></head><body>
    <header><p class="institution">${escape(fields.institution)}</p><h1>${escape(title)}</h1></header>
    <h2 class="part-title">${text("examAdministrativePart")}</h2>
    <div class="admin">
    ${field("examSubject", fields.subject)}${field("examTeacher", fields.teacher)}
    ${field("examPeriod", fields.period)}${field("examLevel", fields.level)}
    ${field("duration", `${duration} ${label("examMinutes")}`)}${field("examTotalPoints", points)}
    ${field("examEarnedPoints")}${field("examGrade")}${field("examPercentage")}${field("examStudent")}
    ${field("examSection", fields.section)}${field("examDate", fields.date)}${field("examGuardianSignature", "", true)}
    </div>
    <h2 class="part-title">${text("examTechnicalPart")}</h2>
    ${paragraph("examObjectives", fields.objectives)}
    ${paragraph("examGeneralInstructions", fields.instructions)}
    ${paragraph("examMaterials", fields.resources)}
    ${paragraph("instructions", label("examSectionInstructions"))}
    ${paragraph("rubric", fields.rubric)}
    ${sections}</body></html>`
}
