export const questionSectionOrder = ["single", "multiple", "binary", "matching", "short", "essay"]

export function questionSection(question?: { kind: string; options: readonly { id: string }[] }) {
  if (!question) return "questions"
  if (
    question.kind === "single" &&
    question.options.length === 2 &&
    question.options.some(({ id }) => id === "yes") &&
    question.options.some(({ id }) => id === "no")
  ) return "binary"
  return question.kind
}

export function questionSectionRank(section: string) {
  const index = questionSectionOrder.indexOf(section)
  return index === -1 ? questionSectionOrder.length : index
}

export function navigationSections(sections: readonly string[]) {
  const groups: { label: string; count: number }[] = []
  for (const label of sections) {
    const last = groups.at(-1)
    if (last?.label === label) last.count++
    else groups.push({ label, count: 1 })
  }
  return groups
}
