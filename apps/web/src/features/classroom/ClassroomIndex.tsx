import { PendingButton } from "../../components/PendingButton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { WeeklySchedule } from "../academic/WeeklySchedule"
import { PageHeading } from "../../components/WorkspaceUI"
import { Link, useParams } from "react-router-dom"
import { useMutation, useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { buttonVariants } from "@workspace/ui/components/button"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { contextOptions } from "../institutional/directory"
import { classroomManagementOptions, classroomOptions, control, panel, pathFor, send } from "../../services/classroom"
import { ClassroomDirectory } from "./ClassroomDirectory"

export function ClassroomIndex() {
  const { institutionId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("classroom")
  const token = session?.user.id ?? ""
  const valid = z.guid().safeParse(institutionId).success && !!token
  const context = useQuery({ ...contextOptions(token), enabled: valid })
  const institutionName = context.data?.institutions.find(item => item.id === institutionId)?.name
  const groups = useQuery({ ...classroomOptions(institutionId, token), enabled: valid })
  const access = useQuery({ ...classroomManagementOptions(institutionId, token), enabled: valid })
  const manage = access.data?.manage ?? false
  const showSchedule = manage || access.data?.my_groups
  const grant = useMutation({
    mutationFn: ({
      group,
      ...data
    }: {
      group: string
      membership_id: string
      team_key: string | null
      status: string
    }) =>
      send(
        `${pathFor(institutionId)}/classrooms/${group}/participants`,
        token,
        z.object({ id: z.guid() }),
        data,
        "PUT"
      ),
  })
  return (
    <>
      <PageHeading context={institutionName} title={manage ? t("academic:classroomsTab") : access.data?.my_groups ? t("academic:myClassrooms") : t("classroom")} description={t("courseDirectoryHint")} />
      <Tabs defaultValue="classrooms" className="gap-4">
        {showSchedule && <TabsList variant="line" aria-label={t("sections")}>
          <TabsTrigger value="classrooms">{t("academic:classroomsTab")}</TabsTrigger>
          <TabsTrigger value="schedule">{t("academic:scheduleTitle")}</TabsTrigger>
        </TabsList>}
        <TabsContent value="classrooms" className="grid gap-4">
      {!valid ? <p role="alert">{t("invalidRoute")}</p> : <ClassroomDirectory
        key={institutionId + "/" + token}
        headingAs="h2"
        manage={manage}
        rooms={(groups.data ?? []).map(room => ({ ...room, institutionId }))}
        loading={groups.isFetching}
        error={groups.isError}
        emptyMessage={access.isError ? t("noInstitutionalClassroomAccess") : t(manage ? "classroomNoActiveRooms" : "noAssignedClassrooms")}
        action={access.data?.manage && <Link to={pathFor(institutionId) + "/classrooms/new"} className={buttonVariants()}>
          {t("academic:createClassroom")}
        </Link>}
      />}
      {access.data?.manage && (
        <section className={panel}>
          <h2 className="text-lg font-medium">{t("manageAccess")}</h2>
          <form
            className="flex flex-col gap-4"
            onSubmit={(event) => {
              event.preventDefault()
              const data = new FormData(event.currentTarget)
              const group = String(data.get("group")),
                membership_id = String(data.get("membership"))
              if (
                !z.guid().safeParse(group).success ||
                !z.guid().safeParse(membership_id).success
              )
                return
              grant.mutate({
                group,
                membership_id,
                team_key: String(data.get("team") ?? "") || null,
                status: String(data.get("status")),
              })
            }}
          >
            <label>
              {t("groupId")}
              <input className={control} name="group" required />
            </label>
            <label>
              {t("membershipId")}
              <input className={control} name="membership" required />
            </label>
            <label>
              {t("teamKey")}
              <input className={control} name="team" maxLength={80} />
            </label>
            <label>
              {t("state")}
              <select className={control} name="status">
                <option value="active">{t("active")}</option>
                <option value="revoked">{t("revoked")}</option>
              </select>
            </label>
            <PendingButton pending={grant.isPending} pendingAction="saving" type="submit">
              {t("save")}
            </PendingButton>
            {grant.isError && <p role="alert">{t("requestError")}</p>}
            {grant.isSuccess && <p role="status">{t("saved")}</p>}
          </form>
        </section>
      )}
        </TabsContent>
        {showSchedule && <TabsContent value="schedule"><WeeklySchedule institution={institutionId} token={token} manage={manage} /></TabsContent>}
      </Tabs>
    </>
  )
}
