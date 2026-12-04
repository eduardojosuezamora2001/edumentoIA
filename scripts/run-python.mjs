import { existsSync } from "node:fs"
import { spawn } from "node:child_process"
import { fileURLToPath } from "node:url"
import { join } from "node:path"

const root = fileURLToPath(new URL("../", import.meta.url))
const target = process.argv[2]
if (target !== "api" && target !== "worker") {
  console.error("Expected api or worker")
  process.exit(2)
}

const python = join(root, "apps", "api", ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python")
if (!existsSync(python)) {
  console.error("Falta apps/api/.venv. Ejecuta 'uv sync' en apps/api antes de iniciar el proyecto.")
  process.exit(1)
}

const child = spawn(python, process.argv.slice(3), {
  cwd: join(root, "apps", target),
  stdio: "inherit",
  windowsHide: true,
})
child.on("error", error => {
  console.error(`No se pudo iniciar Python: ${error.message}`)
  process.exitCode = 1
})
child.on("exit", (code, signal) => {
  process.exitCode = signal ? 130 : (code ?? 1)
})
