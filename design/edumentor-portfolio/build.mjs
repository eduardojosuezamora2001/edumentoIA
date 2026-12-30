// Build the preview separately from production, with the real UI and an in-memory API.
import fs from "node:fs"
import path from "node:path"
import { createRequire } from "node:module"
import { pathToFileURL } from "node:url"
const root = path.resolve(import.meta.dirname, "../../apps/web")
const read = (file) => fs.readFileSync(file, "utf8")
const src = (name) => read(path.join(import.meta.dirname, "src", name))
const { build } = await import(
  pathToFileURL(createRequire(path.join(root, "package.json")).resolve("vite"))
)
const plugin = {
  name: "edumentor-portfolio",
  enforce: "pre",
  transform(code, id) {
    if (id.endsWith("/src/features/insights/useMonitoringStream.ts")) {
      // MonitoringPanel still reads the current snapshot from the local service.
      return { code: "export function useMonitoringStream(){return 'live'}", map: null }
    }
    if (id.endsWith("/src/features/curriculum/GroupReferences.tsx")) {
      return {
        code: code.replace(
          /<PendingButton pending=\{download.isPending\}[\s\S]*?<\/PendingButton>/,
          "<small>Fuente de ejemplo para la demostración.</small>",
        ),
        map: null,
      }
    }
    if (id.endsWith("/src/features/classroom/QuestionGenerator.tsx")) {
      const sample = `<section className="grid gap-3">
       <p className="edu-note">Simulación local con dos preguntas de selección única. Las respuestas y sus fuentes se pueden revisar antes de guardar.</p>
       <p>{subjectName} · {planning?.title}</p>
       <PendingButton type="button" className="w-fit" pending={busy} disabled={!planning}
        onClick={()=>planning && generate.mutate({
          request_id:crypto.randomUUID(),planning_id:planning.id,topic:planning.title,files:[],
          activity_kind:"quiz",output_format:"questionnaire",difficulty:"medium",
          distribution:{single:{count:2,points:5}},language:"es-CR"
        })}>Generar cuestionario de ejemplo</PendingButton>
     </section>`
      const form = /<form onSubmit=\{submit\}[\s\S]*?<\/form>/
      if (!form.test(code)) throw Error("Revisar QuestionGenerator")
      return { code: code.replace(form, () => sample), map: null }
    }
    if (id.endsWith("/src/features/classroom/ClassroomPage.tsx")) {
      // Keep the selected group when closing an activity draft.
      return {
        code: code
          .replace("onActivitySaved={() => {", 'onActivitySaved={() => { setTab("activities");')
          .replaceAll(
            "/teacher-library?institution=${institutionId}",
            "/institutions/${institutionId}/classrooms/${groupId}",
          ),
        map: null,
      }
    }
    if (id.endsWith("/src/main.tsx")) return { code: src("entry.tsx"), map: null }
    if (id.endsWith("/src/services/http.ts")) return { code: src("store.ts"), map: null }
    if (id.endsWith("/src/features/auth/provider.tsx"))
      return {
        code: "import {person} from '../../services/http'; export function useAuth(){return {session:{user:person},loading:false}}",
        map: null,
      }
    if (id.endsWith("/src/i18n/config.ts"))
      return {
        code: code
          .replace('localStorage.getItem("language")', '"es-CR"')
          .replace('localStorage.setItem("language", language)', ""),
        map: null,
      }
    if (id.endsWith("/src/env.ts")) return { code: 'export const env={VITE_API_URL:""}', map: null }
  },
}
const result = await build({
  root,
  plugins: [plugin],
  base: "./",
  logLevel: "error",
  envFile: false,
  build: {
    write: false,
    copyPublicDir: false,
    cssCodeSplit: false,
    modulePreload: false,
    rolldownOptions: { output: { codeSplitting: false } },
  },
})
const files = (Array.isArray(result) ? result : [result]).flatMap((item) => item.output)
const chunks = files.filter((o) => o.type === "chunk")
if (chunks.length !== 1) throw Error("Se esperaba un solo JS: " + chunks.length)
const uri = (kind, buf) => "data:" + kind + ";base64," + buf.toString("base64")
const asset = (id) => fs.readFileSync(path.join(root, "public", id))
let css = files.find((o) => o.fileName.endsWith(".css")).source.toString()
css = css.replace(/url\((['"]?)([^)'"]+)\1\)/g, (all, q, ref) => {
  if (ref.startsWith("data:")) return all
  const local = files.find((f) => path.basename(f.fileName) === path.basename(ref))
  if (!ref.endsWith(".woff2")) throw Error(ref)
  return (
    "url(" +
    uri("font/woff2", local ? Buffer.from(local.source) : asset("/fonts/" + path.basename(ref))) +
    ")"
  )
})
const script = chunks[0].code.replaceAll("</script", "<\\/script")
if (script.includes("supabase.co") || script.includes("VITE_SUPABASE"))
  throw Error("Revisar imports de autenticación")
const html = `<!doctype html>
<html lang="es-CR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; img-src data: blob:; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>EduMentor AI · Demo interactiva</title>
<style>${css}\n${src("preview.css")}</style>
</head>
<body><div id="root"></div><script type="module">${script}</script></body></html>`
fs.writeFileSync(path.join(import.meta.dirname, "index.html"), html)
console.log("Demo autónoma ·", Buffer.byteLength(html), "bytes")
