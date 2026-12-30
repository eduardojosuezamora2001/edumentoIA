import "@workspace/ui/globals.css"
import "./components/brand.css"
import "./i18n/config"
import { createRoot } from "react-dom/client"
import { useEffect, useState } from "react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Routes, Route, Link, useLocation, Navigate } from "react-router-dom"
import { NuqsAdapter } from "nuqs/adapters/react-router/v7"
import { Toaster } from "sonner"
import { Button } from "@workspace/ui/components/button"
import { TooltipProvider } from "@workspace/ui/components/tooltip"
import { HugeiconsIcon } from "@hugeicons/react"
import {
  BookOpen01Icon,
  DashboardSquare01Icon,
  StudentIcon,
  ChartLineData01Icon,
  CheckmarkCircle02Icon,
  RefreshIcon,
  Maximize01Icon,
  Minimize01Icon,
  ArrowRight01Icon,
  School01Icon,
  Menu01Icon,
  Cancel01Icon,
} from "@hugeicons/core-free-icons"
import { BrandMark } from "./components/BrandMark"
import { ClassroomDirectory } from "./features/classroom/ClassroomDirectory"
import { ClassroomPage } from "./features/classroom/ClassroomPage"
import { AttemptPage } from "./features/classroom/AttemptPage"
import { ActivityResultsPage } from "./features/classroom/ActivityResultsPage"
import { AttendancePage } from "./features/attendance/AttendancePage"
import { GradebookPage } from "./features/gradebook/GradebookPage"
import { InsightsPage } from "./features/insights/InsightsPage"
import { rooms, person, changeRole, reset } from "./services/http"

const home = "/classrooms"
const school = "/institutions/:institutionId/classrooms/:groupId"
const classroom = (room) => "/institutions/" + room.institutionId + "/classrooms/" + room.id
const icon = (name, size = 19) => <HugeiconsIcon icon={name} size={size} aria-hidden />
const framed = window.parent !== window

function Directory({ teacher }) {
  return (
    <div className="edu-home">
      <div className="edu-banner">
        <div>
          <p>{teacher ? "Espacio docente" : "Espacio estudiantil"}</p>
          <h1>Mis aulas</h1>
          <Link to={classroom(rooms[0]) + (teacher ? "/attendance" : "")}>
            {teacher ? "Pasar lista en Ciencias" : "Practicar Ciencias"} {icon(ArrowRight01Icon, 18)}
          </Link>
        </div>
        <div className="edu-art" aria-hidden>
          <div className="edu-book blue"></div>
          <div className="edu-book jade">
            <i />
            <span>8°</span>
          </div>
          <div className="edu-pencil" />
        </div>
      </div>
      <ClassroomDirectory rooms={rooms} loading={false} error={false} headingAs="h2" />
    </div>
  )
}

function Workspace({ teacher, switchMode, restart }) {
  const { pathname, search } = useLocation()
  const group = rooms.find((r) => pathname.startsWith(classroom(r))) ?? rooms[0]
  const url = classroom(group)
  const [expanded, setExpanded] = useState(false)
  const [open, setOpen] = useState(false)
  const navigation = [
    [home, "Mis aulas", DashboardSquare01Icon],
    [url, "Aula virtual", BookOpen01Icon],
    ...(teacher
      ? [
          [url + "/attendance", "Asistencia", CheckmarkCircle02Icon],
          [url + "/grades", "Calificaciones", StudentIcon],
          [url + "/insights?section=analytics", "Analítica", ChartLineData01Icon],
        ]
      : []),
  ]
  useEffect(() => {
    setOpen(false)
    window.scrollTo(0, 0)
  }, [pathname])
  useEffect(() => {
    function receive(event) {
      if (event.source === window.parent && event.data?.gym === "expanded") setExpanded(event.data.value)
    }
    window.addEventListener("message", receive)
    return () => window.removeEventListener("message", receive)
  }, [])
  return (
    <div className="edu-shell">
      <header className="edu-bar">
        <Button
          className="edu-menu"
          variant="ghost"
          size="icon"
          aria-label="Menú"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {icon(open ? Cancel01Icon : Menu01Icon)}
        </Button>
        <Link to={home} className="edu-logo">
          <BrandMark />
          EduMentor <span>AI</span>
        </Link>
        <span className="edu-label">Demo interactiva · Datos ficticios</span>
        <div className="edu-modes">
          {[true, false].map((role) => (
            <Button
              key={String(role)}
              variant={teacher === role ? "default" : "ghost"}
              size="sm"
              aria-pressed={teacher === role}
              onClick={() => switchMode(role, url)}
            >
              {role ? "Docente" : "Estudiante"}
            </Button>
          ))}
        </div>
        <Button
          variant="ghost"
          size="icon"
          title="Reiniciar demo"
          aria-label="Reiniciar demo"
          onClick={restart}
        >
          {icon(RefreshIcon)}
        </Button>
        {framed && (
          <Button
            variant="ghost"
            size="icon"
            title="Ampliar o reducir"
            aria-label="Ampliar o reducir"
            onClick={() => parent.postMessage({ gym: expanded ? "close" : "expand" }, "*")}
          >
            {icon(expanded ? Minimize01Icon : Maximize01Icon)}
          </Button>
        )}
      </header>
      <aside className={open ? "edu-side is-open" : "edu-side"}>
        <div className="edu-school">
          {icon(School01Icon, 22)}
          <div>
            Colegio Valle Azul<small>Curso lectivo 2026</small>
          </div>
        </div>
        <nav aria-label="Navegación del aula">
          {navigation.map(([href, title, symbol]) => (
            <Link
              key={href}
              to={href}
              onClick={() => setOpen(false)}
              aria-current={
                (
                  href === url
                    ? pathname === url ||
                      pathname.includes("/attempts/") ||
                      pathname.includes("/activities/")
                    : pathname === href.split("?")[0]
                )
                  ? "page"
                  : undefined
              }
            >
              {icon(symbol)}
              {title}
            </Link>
          ))}
        </nav>
        <div className="edu-profile">
          <b>{teacher ? "SM" : "AV"}</b>
          <div>
            {person.name}
            <small>{teacher ? "Docente" : "Estudiante"}</small>
          </div>
        </div>
      </aside>
      <main className="edu-main">
        {pathname !== home && (
          <Link className="edu-back" to={pathname === url ? home : url}>
            ← {pathname === url ? "Mis aulas" : group.subject_name + " · " + group.code}
          </Link>
        )}
        {(new URLSearchParams(search).has("generation") ||
          new URLSearchParams(search).has("generationPreview")) && (
          <p className="edu-note">
            Vista simulada con preguntas de ejemplo de {group.subject_name}. Los cambios se conservan hasta
            reiniciar la demo.
          </p>
        )}
        <Routes>
          <Route path={home} element={<Directory teacher={teacher} />} />
          <Route path={school} element={<ClassroomPage />} />
          <Route path={school + "/attempts/:attemptId"} element={<AttemptPage />} />
          {teacher && (
            <>
              <Route path={school + "/activities/:activityId/results"} element={<ActivityResultsPage />} />
              <Route path={school + "/attendance"} element={<AttendancePage />} />
              <Route path={school + "/grades"} element={<GradebookPage />} />
              <Route path={school + "/insights"} element={<InsightsPage />} />
            </>
          )}
          <Route path="/teacher-library" element={<Navigate to={url} replace />} />
          <Route path="*" element={<Navigate to={home} replace />} />
        </Routes>
      </main>
      <Toaster />
    </div>
  )
}

function Preview() {
  const [mode, setMode] = useState({ teacher: true, version: 0, route: home })
  const [client] = useState(
    () => new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } }),
  )
  function start(teacher, route) {
    changeRole(teacher)
    client.clear()
    setMode({ teacher, version: mode.version + 1, route })
  }
  return (
    <TooltipProvider>
      <QueryClientProvider client={client}>
        <MemoryRouter key={mode.version} initialEntries={[mode.route]}>
          <NuqsAdapter>
            <Workspace
              teacher={mode.teacher}
              switchMode={(role, currentRoom) => {
                if (role !== mode.teacher) start(role, role ? home : currentRoom)
              }}
              restart={() => {
                reset()
                start(true, home)
              }}
            />
          </NuqsAdapter>
        </MemoryRouter>
      </QueryClientProvider>
    </TooltipProvider>
  )
}
createRoot(document.getElementById("root")!).render(<Preview />)
