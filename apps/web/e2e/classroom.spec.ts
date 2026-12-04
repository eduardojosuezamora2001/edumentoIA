import { expect, test, type Page } from "@playwright/test"

const id = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const path = `/institutions/${id}/classrooms/${id}`
const content = {
  kind: "single",
  prompt: "¿Qué enseña la fuente de redes?",
  options: [
    { id: "a", text: "Seguridad" },
    { id: "b", text: "Otro tema" },
  ],
  expected: ["a"],
  pairs: {},
  points: "1",
  difficulty: "medium",
  subject_id: id,
  objectives: [],
  feedback: "Revisar fuente",
  state: "draft",
}

async function session(page: Page, teacher = true) {
  // Browser-only contract fixtures: requests never reach Supabase or the real API.
  await page.addInitScript(() => {
    localStorage.setItem("language", "es-CR")
    localStorage.setItem("theme", "light")
  })
  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url())
    let data: unknown = []
    if (url.pathname.endsWith("/auth/session"))
      data = { user: { id, email: "browser@example.test" } }
    else if (url.pathname.endsWith("profiles/me"))
      data = { id, email: "browser@example.test" }
    else if (url.pathname.endsWith("/access"))
      data = { teacher, ai_available: teacher, storage_available: true }
    else if (url.pathname.endsWith("/references"))
      data = [
        {
          edition_id: id,
          edition_number: 1,
          kind: "institutional_plan",
          version_id: id,
          version_number: 1,
          document_title: "Fuente curricular sintética",
          provenance: "Synthetic",
          license: "Synthetic",
        },
      ]
    else if (url.pathname.includes("question-generations"))
      data = {
        id,
        status: "ready",
        attempts: 1,
        error_code: null,
        results: [
          {
            content,
            sources: [
              {
                chunk_id: id,
                version_id: id,
                page: 2,
                section: "Redes",
                quote: "La fuente trata sobre redes seguras.",
                document_title: "Fuente curricular sintética",
                version_number: 1,
              },
            ],
          },
        ],
      }
    else if (url.pathname.endsWith(`/attempts/${id}`))
      data = {
        id,
        status: "in_progress",
        number: 1,
        revision: 0,
        server_time: new Date().toISOString(),
        expires_at: new Date(Date.now() + 600000).toISOString(),
        answers: {},
        grades: null,
        questions: [
          {
            id,
            points: "1",
            kind: "single",
            prompt: "Selecciona una respuesta",
            options: content.options,
          },
        ],
      }
    await route.fulfill({ json: data })
  })
}

test("teacher generates and reviews cited drafts with keyboard on light and dark layouts", async ({
  page,
}, testInfo) => {
  await session(page)
  await page.goto(`${path}`)
  await page.getByRole("tab", { name: "Referencias curriculares", exact: true }).click()
  await expect(page.getByText("Fuente curricular sintética", { exact: true })).toBeVisible()
  await expect(page.getByText(/Planeamiento institucional/)).toBeVisible()
  await page.getByRole("tab", { name: "Generador IA", exact: true }).click()
  await page.getByRole("checkbox", { name: "Fuente curricular sintética · v1" }).check()
  const topic = page.getByLabel("Tema y objetivos de las preguntas")
  await topic.focus()
  await page.keyboard.type("Seguridad de redes")
  await page
    .getByRole("button", { name: "Generar borradores", exact: true })
    .click()
  await expect(
    page.getByText("La fuente trata sobre redes seguras.")
  ).toBeVisible()
  await page.getByRole("button", { name: "Revisar y editar pregunta" }).click()
  await expect(
    page.getByRole("combobox", { name: "Estado", exact: true })
  ).toHaveValue("draft")
  await expect(
    page.getByRole("textbox", { name: "Enunciado", exact: true })
  ).toHaveValue(content.prompt)
  for (const theme of ["light", "dark"]) {
    await page.getByRole("button", { name: "Preferencias" }).click()
    await page
      .getByRole("combobox", { name: "Tema", exact: true })
      .selectOption(theme)
    await page.getByRole("button", { name: "Cerrar", exact: true }).click()
    await expect(page.locator("html")).toHaveClass(
      theme === "dark" ? /dark/ : /light/
    )
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth
      )
    ).toBe(true)
    const contrast = await page
      .locator("#question-generator-title + p")
      .evaluate((element) => {
        const canvas = document.createElement("canvas")
        canvas.width = canvas.height = 1
        const context = canvas.getContext("2d")!
        const pixel = (color: string) => {
          context.clearRect(0, 0, 1, 1)
          context.fillStyle = color
          context.fillRect(0, 0, 1, 1)
          return [...context.getImageData(0, 0, 1, 1).data]
        }
        const luminance = (values: number[]) =>
          values
            .slice(0, 3)
            .map((value) => value / 255)
            .map((value) =>
              value <= 0.04045
                ? value / 12.92
                : ((value + 0.055) / 1.055) ** 2.4
            )
            .reduce(
              (total, value, index) =>
                total + value * [0.2126, 0.7152, 0.0722][index],
              0
            )
        let background: Element | null = element
        while (
          background &&
          pixel(getComputedStyle(background).backgroundColor)[3] === 0
        )
          background = background.parentElement
        const foreground = luminance(pixel(getComputedStyle(element).color))
        const backdrop = luminance(
          pixel(
            background ? getComputedStyle(background).backgroundColor : "white"
          )
        )
        return (
          (Math.max(foreground, backdrop) + 0.05) /
          (Math.min(foreground, backdrop) + 0.05)
        )
      })
    expect(contrast).toBeGreaterThanOrEqual(4.5)
    await page.screenshot({
      path: testInfo.outputPath(`generator-${theme}.png`),
      fullPage: true,
    })
  }
})

test("student cannot see the teacher generator or expected answers", async ({
  page,
}) => {
  await session(page, false)
  await page.goto(`${path}/attempts/${id}`)
  await expect(page.getByRole("heading", { name: "Intento 1" })).toBeVisible()
  await expect(page.getByRole("tab", { name: "Generador IA" })).toHaveCount(
    0
  )
  await expect(page.getByLabel("Estado", { exact: true })).toHaveCount(0)
  await expect(page.getByText("Revisar fuente", { exact: true })).toHaveCount(0)
  const option = page.getByRole("radio", { name: "Seguridad" })
  await expect(option).toBeEnabled()
  await option.focus()
  await page.keyboard.press("Space")
  await expect(option).toBeChecked()
})
