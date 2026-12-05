import { PendingButton } from "../../components/PendingButton"
import { allOptions, classroomResult, teacherOption, teachingOption, type resourceOption } from "./classroom-setup-options"
import { WeeklySchedule } from "./WeeklySchedule"
import { SectionAssignments } from "./SectionAssignments"
import { toast } from "sonner"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { FormDialog, PageHeading } from "../../components/WorkspaceUI"
import { useState } from "react"
import {
  useMutation,
  useQueries,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import { Link, useParams } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Input } from "@workspace/ui/components/input"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"
import { Choice } from "./CatalogScopeFields"
import { catalogCycles, catalogItem, catalogRegulation, post, scopeGrades } from "./catalog-contract"

const uuid = z.guid()
const resources = [
  "programs",
  "levels",
  "sections",
  "campuses",
  "periods",
  "subjects",
] as const
function resourceChoices(rows: z.infer<typeof resourceOption>[] | undefined) {
  return (rows ?? []).map((row) => ({
    id: row.id,
    label: [row.code, row.name].filter(Boolean).join(" · ") || row.id,
  }))
}

export function InstitutionCatalog() {
  const { institutionId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("academic")
  if (!session || !uuid.safeParse(institutionId).success)
    return <p role="alert">{t("invalidRoute")}</p>
  return (
    <CatalogScreen
      key={institutionId}
      institution={institutionId}
      token={session.user.id}
    />
  )
}

function CatalogScreen({
  institution,
  token,
}: {
  institution: string
  token: string
}) {
  const { t } = useTranslation("academic")
  const cache = useQueryClient()
  const [assignOpen, setAssignOpen] = useState(false)
  const [program, setProgram] = useState("")
  const [adoptionItem, setAdoptionItem] = useState("")
  const [option, setOption] = useState("")
  const path = `/institutions/${institution}/academic-catalog`
  const key = ["institution-catalog", institution, token]
  const regulationPath = `${path}/adoptions/${option}/regulation`
  const regulation = useQuery({
    queryKey: ["adopted-regulation", regulationPath, token],
    enabled: !!option,
    queryFn: () => api(regulationPath, token, catalogRegulation.nullable()),
  })
  const openRegulation = useMutation({
    mutationFn: () => api(`${regulationPath}/source`, token, z.object({ url: z.url() })),
    onSuccess: ({ url }) => window.open(url, "_blank", "noopener,noreferrer"),
  })
  const items = useQuery({
    queryKey: key,
    retry: false,
    queryFn: () => api(path, token, z.array(catalogItem)),
  })
  const cycles = useQuery({
    queryKey: [...key, "cycles"],
    queryFn: () => api(`${path}/cycles`, token, catalogCycles),
  })
  const adopted = useQuery({
    queryKey: [...key, "adopted"],
    enabled: items.isSuccess,
    queryFn: () =>
      api(`${path}/teaching-options`, token, z.array(teachingOption)),
  })
  const teachers = useQuery({
    queryKey: [...key, "teachers"],
    enabled: items.isSuccess,
    queryFn: () => api(`${path}/teachers`, token, z.array(teacherOption)),
  })
  const lookups = useQueries({
    queries: resources.map((resource) => ({
      queryKey: [...key, resource],
      enabled: items.isSuccess,
      queryFn: () => allOptions(institution, resource, token),
    })),
  })
  const [programs, levels, sections, campuses, periods, subjects] = lookups.map(
    (lookup) => lookup.data
  )
  const adopt = useMutation({
    mutationFn: (form: FormData) =>
      api(
        `${path}/adoptions`,
        token,
        z.object({ id: uuid }),
        post({
          item_id: form.get("item"),
          program_id: form.get("program"),
          level_id: form.get("level") || null,
          existing_subject_id: form.get("existing") || null,
        })
      ),
    onSuccess: () => {
      toast.success(t("saved"))
      return cache.invalidateQueries({ queryKey: key })
    },
  })
  const assign = useMutation({
    mutationFn: (form: FormData) =>
      api(
        `${path}/classrooms`,
        token,
        classroomResult,
        post({
          program_subject_id: form.get("subject"),
          campus_id: form.get("campus"),
          membership_id: form.get("teacher"),
          capacity: Number(form.get("capacity")),
          period_id: form.get("period"),
          code: form.get("groupCode"),
        })
      ),
    onSuccess: () => {
      setAssignOpen(false)
      toast.success(t("saved"))
      return Promise.all(
        [
          "academic",
          "academic-reference",
          "classrooms",
          "my-groups",
          "catalog-classroom-reference",
        ].map((name) =>
          cache.invalidateQueries({ queryKey: [name, institution] })
        )
      )
    },
  })
  const chosen = adopted.data?.find((row) => row.id === option)
  const selectedItem = items.data?.find((row) => row.id === adoptionItem)
  const allowedGrades = scopeGrades(cycles.data ?? [], selectedItem?.cycle_code, selectedItem?.grade_position)
  const compatibleLevels = levels?.filter((level) =>
    level.program_id === program &&
    (!allowedGrades.length || allowedGrades.includes(level.position ?? 0))
  )
  const activePeriods = periods?.filter((row) => row.status === "active")
  const failed =
    items.isError ||
    cycles.isError ||
    adopted.isError ||
    teachers.isError ||
    lookups.some((query) => query.isError)
  return (
    <section className="grid gap-4">
      <Link
        className="text-sm underline"
        to={`/institutions/${institution}/academic/subjects`}
      >
        {t("academic")}
      </Link>
      <PageHeading title={t("institutionCatalog")} />
      {failed && <p role="alert">{t("requestError")}</p>}
      {(items.isPending || cycles.isPending ||
        (items.isSuccess &&
          (adopted.isPending ||
            teachers.isPending ||
            lookups.some((query) => query.isPending)))) && (
        <p role="status">{t("loading")}</p>
      )}
      {items.isSuccess && (
        <Tabs defaultValue="adopt" className="min-w-0 gap-4">
          <div className="max-w-full overflow-x-auto pb-1">
            <TabsList variant="line" aria-label={t("institutionCatalog")}>
              <TabsTrigger value="adopt">{t("catalogAdopt")}</TabsTrigger>
              <TabsTrigger value="assign">{t("catalogAssign")}</TabsTrigger>
              <TabsTrigger value="schedule">{t("scheduleTitle")}</TabsTrigger>
            </TabsList>
          </div>
          <TabsContent value="adopt">
          <form
            className="grid gap-3 rounded-lg border p-4 sm:grid-cols-2"
            onSubmit={(event) => {
              event.preventDefault()
              adopt.mutate(new FormData(event.currentTarget))
            }}
          >
            <h2 className="text-lg font-medium sm:col-span-2">
              {t("catalogAdopt")}
            </h2>
            {items.data.length === 0 && (
              <p className="sm:col-span-2" role="status">
                {t("catalogEmpty")}
              </p>
            )}
            <Choice
              name="item"
              label={t("organizationCatalog")}
              value={adoptionItem}
              onChange={setAdoptionItem}
              options={items.data.map((item) => ({
                id: item.id,
                label: [
                  item.code,
                  item.name,
                  item.cycle_code && t(`catalogCycle_${item.cycle_code}`),
                  item.grade_position && t("catalogGradeName", { grade: item.grade_position }),
                ].filter(Boolean).join(" · "),
              }))}
            />
            <Choice
              name="program"
              label={t("programs")}
              value={program}
              onChange={setProgram}
              options={resourceChoices(
                programs?.filter((row) => row.status !== "archived")
              )}
            />
            <Choice
              key={`${program}:${adoptionItem}`}
              name="level"
              label={t("levels")}
              options={resourceChoices(compatibleLevels)}
              optional={!allowedGrades.length}
            />
            {program && !!allowedGrades.length && compatibleLevels?.length === 0 && (
              <p className="text-sm text-muted-foreground" role="status">{t("catalogNoCompatibleGrades")}</p>
            )}
            <Choice
              name="existing"
              label={t("catalogExistingSubject")}
              options={resourceChoices(
                subjects?.filter((row) => row.status === "active")
              )}
              optional
            />
            <PendingButton pending={adopt.isPending}
              type="submit"
              className="justify-self-start"
              disabled={adopt.isPending || !items.data.length || !cycles.isSuccess || (!!allowedGrades.length && !compatibleLevels?.length)}
            >
              {t("catalogAdopt")}
            </PendingButton>
            {adopt.isError && (
              <p role="alert">
                {t(
                  adopt.error instanceof ApiError && adopt.error.status === 409
                    ? "catalogAdoptConflict"
                    : "requestError"
                )}
              </p>
            )}
            {adopt.isSuccess && <p role="status">{t("saved")}</p>}
          </form>
          </TabsContent>
          <TabsContent value="assign" className="grid gap-5 rounded-lg border bg-card p-5">
          <SectionAssignments institution={institution} token={token} teachers={teachers.data ?? []}
            subjects={adopted.data ?? []} campuses={resourceChoices(campuses?.filter(row => row.status === "active"))}
            sections={(sections ?? []).flatMap(row => row.status === "active" && row.program_id && row.level_id &&
              activePeriods?.some(period => period.id === row.period_id)
                ? [{ id: row.id, label: row.code || row.name || row.id, program_id: row.program_id, level_id: row.level_id }]
                : [])} />
          <div>
          <FormDialog open={assignOpen} onOpenChange={setAssignOpen} title={t("catalogDirectCourse")} trigger={t("catalogDirectCourse")} pending={assign.isPending}>
          <form
            className="grid gap-3 rounded-lg border p-4 sm:grid-cols-2"
            onSubmit={(event) => {
              event.preventDefault()
              assign.mutate(new FormData(event.currentTarget))
            }}
          >
            <h2 className="text-lg font-medium sm:col-span-2">
              {t("catalogAssign")}
            </h2>
            <p className="text-sm text-muted-foreground sm:col-span-2">
              {t("catalogAssignHelp")}
            </p>
            <Choice
              name="subject"
              label={t("subjects")}
              options={adopted.data ?? []}
              value={option}
              onChange={setOption}
            />
            {option && regulation.isPending && <p role="status">{t("loading")}</p>}
            {(regulation.isError || openRegulation.isError) && <p role="alert">{t("requestError")}</p>}
            {regulation.data && (
              <div className="grid gap-2 text-sm">
                <span>{t("catalogRegulation")} · {regulation.data.title} · v{regulation.data.number}</span>
                <PendingButton pending={openRegulation.isPending} type="button" variant="outline" className="justify-self-start" onClick={() => openRegulation.mutate()}>
                  {t("catalogOpenRegulation")}
                </PendingButton>
              </div>
            )}
            <Choice
              name="teacher"
              label={t("teacher")}
              options={teachers.data ?? []}
            />
                <Choice
                  key={option}
                  name="period"
                  label={t("periods")}
                  options={resourceChoices(
                    activePeriods?.filter(
                      (row) => row.program_id === chosen?.program_id
                    )
                  )}
                />
                <label className="grid gap-1 text-sm">
                  {t("code")}
                  <Input name="groupCode" maxLength={40} required />
                </label>
            <Choice
              name="campus"
              label={t("campuses")}
              options={resourceChoices(
                campuses?.filter((row) => row.status === "active")
              )}
            />
            <label className="grid gap-1 text-sm">
              {t("catalogInitialCapacity")}
              <Input
                name="capacity"
                type="number"
                min={1}
                defaultValue={40}
                required
              />
            </label>
            <PendingButton pending={assign.isPending}
              type="submit"
              className="justify-self-start"
              disabled={assign.isPending || !adopted.data?.length}
            >
              {t("catalogAssign")}
            </PendingButton>
            {assign.isError && (
              <p role="alert">
                {t(
                  assign.error instanceof ApiError &&
                    assign.error.status === 409
                    ? "catalogAssignConflict"
                    : "requestError"
                )}
              </p>
            )}
          </form>
          </FormDialog>
          </div>
            {assign.data && (
              <p role="status">
                {t(
                  assign.data.version_id || assign.data.has_regulation
                    ? "catalogClassroomReady"
                    : "catalogClassroomPending"
                )}
              </p>
            )}
          </TabsContent>
          <TabsContent value="schedule"><WeeklySchedule institution={institution} token={token} manage /></TabsContent>
        </Tabs>
      )}
    </section>
  )
}
