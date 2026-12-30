import type { ZodType } from "zod"

const uid = () => crypto.randomUUID()
const school = uid()
const stamp = (minutes = 0) => new Date(Date.now() + minutes * 60000).toISOString()
const teacher = { id: uid(), name: "Sofía Mora" }
const student = { id: uid(), name: "Andrés Vega" }
export let person = teacher
export function changeRole(teaching: boolean) {
  person = teaching ? teacher : student
}

const subjects = [
  [
    "Ciencias",
    "Ecosistemas y biodiversidad",
    "¿Qué organismo produce su propio alimento mediante la fotosíntesis?",
    "Un helecho",
    "Un hongo",
    "Un conejo",
    "¿Qué relación existe entre una abeja y la flor que poliniza?",
    "Mutualismo",
    "Parasitismo",
    "Competencia",
    "Los productores captan energía solar. En el mutualismo las dos especies se benefician.",
  ],
  [
    "Matemáticas",
    "Ecuaciones de primer grado",
    "Si 3x + 4 = 19, ¿cuánto vale x?",
    "5",
    "8",
    "3",
    "¿Cuánto vale x en 2x − 6 = 10?",
    "8",
    "2",
    "4",
    "Despeja la incógnita aplicando la misma operación a ambos lados de la igualdad.",
  ],
  [
    "Español",
    "Recursos literarios",
    "¿Qué recurso aparece en «Tus ojos son dos luceros»?",
    "Metáfora",
    "Hipérbole",
    "Personificación",
    "¿Qué recurso se usa en «El viento susurraba»?",
    "Personificación",
    "Símil",
    "Hipérbole",
    "La metáfora identifica dos ideas. La personificación atribuye cualidades humanas.",
  ],
]
export const rooms = subjects.map(([subject_name], i) => ({
  id: uid(),
  institutionId: school,
  institutionName: "Colegio Valle Azul",
  subject_id: uid(),
  subject_name,
  level_name: "Octavo año",
  code: "8-" + String.fromCharCode(65 + i),
  teacher: true,
  status: "active",
}))
const names = [
  student.name,
  "Camila Rojas",
  "Daniel Castro",
  "Elena Solís",
  "Gabriel Arias",
  "Isabel Vargas",
  "Julián Soto",
  "Lucía Porras",
  "Mateo Cruz",
  "Sara León",
]
function createGroup(room: (typeof rooms)[number], i: number) {
  const [, topic, ...copy] = subjects[i]
  const questions = [0, 4].map((start, index) => ({
    id: uid(),
    version: 1,
    content: {
      prompt: copy[start],
      kind: "single",
      options: [0, 1, 2].map((n) => ({
        id: ["a", "b", "c"][n],
        text: copy[start + 1 + ((n + index) % 3)],
      })),
      expected: [index ? "c" : "a"],
      pairs: {},
      points: "5",
      difficulty: "medium",
      subject_id: room.subject_id,
      objectives: [topic],
      feedback: copy[8],
      state: "approved",
    },
  }))
  const activity = {
    id: uid(),
    group_id: room.id,
    revision: 1,
    status: "published",
    content: {
      title: topic,
      description: "Práctica de " + room.subject_name + " para " + room.code + ".",
      instructions: "Elige una respuesta por pregunta y envía tus respuestas para ver el resultado.",
      kind: "quiz",
      opens_at: stamp(-1440),
      closes_at: stamp(10080),
      points: "10",
      duration_minutes: 15,
      max_attempts: 3,
      show_solutions_on_submit: true,
      submission_mode: "digital",
      rubric: "",
      resources: [],
      questions: questions.map((q) => ({ question_id: q.id, points: q.content.points })),
    },
  }
  const roster = names.map((display_name) => ({ display_name, enrollment_id: uid(), record_id: uid() }))
  const session = {
    group_id: room.id,
    id: uid(),
    label: topic,
    created_at: stamp(),
    occurs_on: stamp().slice(0, 10),
  }
  const scheme = { id: uid(), offering_id: uid(), name: "Evaluación continua", status: "active" }
  const item = {
    id: uid(),
    category_id: uid(),
    group_id: room.id,
    activity_id: activity.id,
    max_points: "10",
  }
  const grades = roster
    .slice(1)
    .map((s, n) => ({
      id: uid(),
      item_id: item.id,
      enrollment_id: s.enrollment_id,
      points: String([9, 10, 8, 7, 9, 8, 10, 9, 6][n]),
      source: "manual",
      source_attempt_id: null,
      status: "published",
      comment: "",
    }))
  const history = {
    id: uid(),
    topic,
    status: "ready",
    attempts: 1,
    error_code: null,
    created_at: stamp(),
    activity_kind: "quiz",
    results: questions.map((q) => ({
      content: { ...q.content, state: "draft" },
      sources: [
        {
          chunk_id: uid(),
          version_id: uid(),
          page: 2,
          section: topic,
          quote: copy[8],
          document_title: "Guía de " + room.subject_name + " · Octavo año",
          version_number: 1,
          source_kind: "planning",
        },
      ],
    })),
  }
  return {
    room,
    scheme,
    item,
    grades,
    roster,
    questions,
    activities: [activity],
    sessions: [session],
    attendance: roster
      .slice(0, 6)
      .map((s, n) => ({
        id: uid(),
        enrollment_id: s.enrollment_id,
        session_id: session.id,
        status: n === 2 ? "late" : "present",
        recorded_at: stamp(),
        observation: "",
      })),
    attempts: [],
    generations: [history],
    signals: [],
    justifications: [],
    planning: {
      id: uid(),
      number: 1,
      level_position: 8,
      title: topic,
      evidence_ref: "Material de muestra · Octavo año",
      published_at: stamp(),
      index_status: "ready",
    },
  }
}
let groups = rooms.map(createGroup)
export function reset() {
  groups = rooms.map(createGroup)
}
export class ApiError extends Error {
  constructor(
    public status: number,
    public detail = "Acción fuera de la demostración",
  ) {
    super(detail)
  }
}
function startAttempt(group, activity) {
  const past = group.attempts.filter((a) => a.activity_id === activity.id)
  const running = past.find((a) => a.status === "in_progress")
  if (running) return running
  const questions = activity.content.questions.map((ref) => {
    const { prompt, kind, options } = group.questions.find((q) => q.id === ref.question_id).content
    return { id: ref.question_id, points: ref.points, kind, options, prompt }
  })
  const attempt = {
    id: uid(),
    activity_id: activity.id,
    student_id: student.id,
    student_name: student.name,
    status: "in_progress",
    number: past.length + 1,
    revision: 0,
    server_time: stamp(),
    expires_at: stamp(activity.content.duration_minutes || 15),
    answers: {},
    questions,
    solutions: null,
    grades: null,
  }
  group.attempts.push(attempt)
  return attempt
}
function gradeAttempt(group, attempt) {
  const activity = group.activities.find((a) => a.id === attempt.activity_id)
  attempt.grades = {}
  attempt.solutions = {}
  let earned = 0,
    total = 0
  for (const q of attempt.questions) {
    const { expected, feedback } = group.questions.find((item) => item.id === q.id).content
    const selected = [attempt.answers[q.id] ?? []].flat()
    const correct = expected.length === selected.length && expected.every((id) => selected.includes(id))
    const points = correct ? q.points : "0"
    earned += Number(points)
    total += Number(q.points)
    attempt.grades[q.id] = { points, feedback, manual: false }
    attempt.solutions[q.id] = expected
  }
  attempt.status = "released"
  activity.student_result = {
    number: attempt.number,
    earned_points: String(earned),
    total_points: String(total),
  }
  if (group.item.activity_id === activity.id) {
    group.grades = group.grades.filter((g) => g.enrollment_id !== group.roster[0].enrollment_id)
    group.grades.unshift({
      id: uid(),
      item_id: group.item.id,
      enrollment_id: group.roster[0].enrollment_id,
      points: String(earned),
      source: "assessment",
      source_attempt_id: attempt.id,
      status: "published",
      comment: "",
    })
  }
}
const totals = (entries) =>
  Object.fromEntries(
    ["present", "late", "absent", "justified"].map((key) => [
      key,
      entries.filter((row) => row.status === key).length,
    ]),
  )
// Forms send numbers, while the classroom responses use decimal strings.
function questionContent(body) {
  const data = body.content ?? body
  return { ...data, points: String(data.points) }
}
function activityContent(defaults, body) {
  const data = { ...defaults, ...(body.content ?? body) }
  return {
    ...data,
    points: String(data.points),
    questions: (data.questions ?? []).map((ref) => ({ ...ref, points: String(ref.points) })),
  }
}
function handle(path, method, body) {
  const [resource, id, action, sub] = path.split("?")[0].split("/").slice(3)
  const g =
    groups.find(
      (group) =>
        group.room.id === action ||
        group.room.id === id ||
        group.sessions.some((s) => s.id === id) ||
        group.activities.some((a) => a.id === id) ||
        group.attempts.some((a) => a.id === id) ||
        group.attendance.some((a) => a.id === id) ||
        group.item.id === id ||
        group.generations.some((job) => job.id === sub) ||
        group.questions.some((q) => q.id === id),
    ) ?? groups[0]
  const {
    room,
    roster,
    questions,
    activities,
    sessions,
    attendance,
    attempts,
    grades,
    item,
    scheme,
    generations,
  } = g
  const group_id = room.id
  const period_id = school
  if (resource === "academic" && id === "capabilities")
    return { manage: false, close_year: false, my_groups: true }
  if (resource === "questions" && method !== "GET") {
    const question = questions.find((q) => q.id === id)
    question.content = questionContent(body)
    question.version++
    return question
  }
  if (resource === "classrooms") {
    if (!id) return rooms
    if (action === "access")
      return { ...room, teacher: person === teacher, ai_available: true, storage_available: false }
    if (action === "activity-summaries") return activities.map((a) => ({ ...a, ...a.content }))
    if (action === "activities") {
      if (method === "POST") {
        const activity = {
          id: uid(),
          group_id,
          status: "draft",
          revision: 1,
          content: activityContent({ ...activities[0].content, questions: [] }, body),
        }
        activities.unshift(activity)
        return activity
      }
      return activities
        .filter((a) => person === teacher || a.status === "published")
        .map((a) => ({ ...a, student_attempt: attempts.findLast((t) => t.activity_id === a.id) }))
    }
    if (action === "questions") {
      if (sub && method === "POST") {
        const existing = questions.find((q) => q.id === sub)
        if (!existing) throw new ApiError(404)
        existing.version++
        existing.content = questionContent(body)
        return existing
      }
      if (method === "POST") {
        const question = { id: uid(), version: 1, content: questionContent(body) }
        questions.unshift(question)
        return question
      }
      return questions
    }
    if (action === "sessions") return sessions
    if (action === "exam-guideline") return { required: false, guideline: null }
    if (action === "question-generations") {
      if (!sub) return generations
      if (sub === "from-planning") {
        // Offline sample: use only the prepared material for this group.
        const sample = structuredClone(createGroup(room, rooms.indexOf(room)).generations[0])
        sample.id = uid()
        sample.created_at = stamp()
        sample.topic = body.topic || g.planning.title
        sample.activity_kind = body.activity_kind
        sample.results = sample.results.map((result) => {
          result.content.points = String(body.distribution?.single?.points ?? 1)
          result.content.difficulty = body.difficulty ?? "medium"
          return result
        })
        generations.unshift(sample)
        return sample
      }
      if (method === "DELETE") {
        const index = generations.findIndex((job) => job.id === sub)
        if (index >= 0) generations.splice(index, 1)
        return { removed: index >= 0 }
      }
      return generations.find((job) => job.id === sub)
    }
  }
  if (resource === "academic-catalog" && sub === "reference")
    return {
      provisioned: true,
      reference: { version_id: g.planning.id, title: g.planning.title, number: 1 },
      regulation: g.planning,
      catalog_item: { id: room.subject_id, name: room.subject_name, code: room.code, kind: "subject" },
    }
  if (resource === "activities") {
    const activity = activities.find((a) => a.id === id)
    if (action === "attempts")
      return method === "POST"
        ? startAttempt(g, activity)
        : attempts.filter((a) => a.activity_id === id).map((a) => ({ ...a, student_name: student.name }))
    if (action === "publish") activity.status = "published"
    if (method === "PUT" || method === "PATCH") {
      activity.content = activityContent(activity.content, body)
      activity.revision++
    }
    if (!action || action === "publish") return activity
  }
  if (resource === "monitoring") {
    if (id === "activities") {
      const activity = activities.find((a) => a.id === action)
      return {
        activity_id: action,
        title: activity.content.title,
        server_time: stamp(),
        attempts: attempts
          .filter((a) => a.activity_id === action)
          .map((a) => ({
            ...a,
            display_name: student.name,
            started_at: a.server_time,
            remaining_seconds: Math.max(0, Math.round((Date.parse(a.expires_at) - Date.now()) / 1000)),
            answered: Object.keys(a.answers).length,
            total_questions: a.questions.length,
            connectivity: "online",
            last_activity_at: stamp(),
            latest_signal: null,
          })),
      }
    }
    if (sub === "events") {
      if (method === "GET") return g.signals.filter((event) => event.attempt_id === action)
      const event = {
        id: uid(),
        attempt_id: action,
        kind: body.kind,
        source: "browser",
        observed_at: stamp(),
        metadata: {},
      }
      g.signals.push(event)
      return event
    }
  }
  if (resource === "attempts") {
    const a = attempts.find((t) => t.id === id)
    if (!a) throw new ApiError(404)
    if (body.answers && a.status === "in_progress") {
      a.answers = body.answers
      a.revision++
    }
    if (action === "submit" && a.status === "in_progress") gradeAttempt(g, a)
    return { ...a, server_time: stamp() }
  }
  if (action === "roster") return roster
  if (action === "sessions") {
    if (method === "GET") return sessions
    const session = {
      id: uid(),
      group_id,
      label: body.label,
      occurs_on: stamp().slice(0, 10),
      created_at: stamp(),
    }
    sessions.unshift(session)
    return session
  }
  if (action === "attendance" && sub === "summary")
    return { group_id, sessions: sessions.length, ...totals(attendance) }
  if (resource === "sessions" && action === "attendance") {
    if (method === "GET") return attendance.filter((a) => a.session_id === id)
    const row = {
      id: uid(),
      session_id: id,
      ...body,
      observation: body.observation ?? "",
      recorded_at: stamp(),
    }
    attendance.push(row)
    return row
  }
  if (resource === "attendance" && action === "justification") {
    const found = g.justifications.find((row) => row.entry_id === id)
    if (sub === "decision")
      return Object.assign(found, {
        status: body.status,
        decision_reason: body.reason,
        decided_at: stamp(),
      })
    if (method === "POST") {
      const entry = {
        id: uid(),
        entry_id: id,
        reason: body.reason,
        status: "submitted",
        submitted_at: stamp(),
        decided_at: null,
        decision_reason: null,
      }
      g.justifications.push(entry)
      return entry
    }
    if (!found) throw new ApiError(404)
    return found
  }
  if (resource === "attendance" && method === "PATCH")
    return Object.assign(
      attendance.find((a) => a.id === id),
      body,
    )
  if (action === "gradebook-config")
    return {
      scheme,
      categories: [{ id: item.category_id, scheme_id: scheme.id, name: "Prácticas", weight: "100" }],
    }
  if (action === "grade-items") return [item]
  if (action === "grades") {
    if (method === "GET") return grades
    const row = grades.find((r) => r.enrollment_id === body.enrollment_id) ?? {
      id: uid(),
      enrollment_id: body.enrollment_id,
      item_id: id,
      source: "manual",
      source_attempt_id: null,
      status: "draft",
    }
    if (!grades.includes(row)) grades.push(row)
    return Object.assign(row, { points: body.points ?? "0", comment: body.comment ?? "" })
  }
  if (sub === "grade-result") {
    const grade = grades.find((r) => r.enrollment_id === action)
    return {
      enrollment_id: action,
      result_percent: grade ? String(Number(grade.points) * 10) : null,
      complete: !!grade,
      closed: false,
    }
  }
  if (action === "academic-report")
    return {
      group_id,
      period_id,
      attendance: totals(attendance),
      active_enrollments: roster.length,
      grade_items: 1,
      published_grades: grades.length,
      complete_enrollments: grades.length,
      closed: false,
    }
  if (resource === "analytics") {
    const count = grades.length
    const mean = grades.reduce((sum, row) => sum + Number(row.points) * 10, 0) / count
    return {
      group_id,
      period_id,
      subject_id: room.subject_id,
      enrolled: roster.length,
      assessments: 1,
      students_with_attempts: count,
      completed_attempts: count,
      released_results: count,
      average_released_percent: mean,
      result_distribution: {
        "90-100": grades.filter((r) => Number(r.points) >= 9).length,
        "70-89": grades.filter((r) => [7, 8].includes(Number(r.points))).length,
        "0-69": grades.filter((r) => Number(r.points) < 7).length,
      },
      activities_published: 1,
      submissions: count,
      delivery_rate_percent: count * 10,
      attendance: totals(attendance),
      monthly_released_average: [{ month: stamp().slice(0, 7), average_percent: mean, count }],
    }
  }
  return []
}
export async function api<T>(
  path: string,
  token: string,
  schema: ZodType<T>,
  init: RequestInit = {},
  onHeaders?: (headers: Headers) => void,
): Promise<T> {
  const data = handle(path, init.method ?? "GET", init.body ? JSON.parse(String(init.body)) : {})
  onHeaders?.(new Headers())
  const parsed = schema.safeParse(structuredClone(data))
  if (!parsed.success) {
    console.warn("Revisar datos", path, parsed.error.issues[0])
    throw new ApiError(422)
  }
  return parsed.data
}
