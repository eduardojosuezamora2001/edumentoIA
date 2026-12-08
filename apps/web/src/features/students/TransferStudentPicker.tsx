import { useId, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { api } from "../../services/http"
import { AcademicRecord, academicRecordSchema, StudentRequestError } from "./AcademicRecord"
import { useStudentSearchLevels } from "./useStudentSearchLevels"

const studentSchema = z.object({ id: z.guid(), display_name: z.string() })
export type TransferStudent = z.infer<typeof studentSchema>

type Props = {
  institutionId: string
  token: string
  student: TransferStudent | null
  onConfirm: (student: TransferStudent) => void
}

export function TransferStudentPicker(props: Props) {
  const { t } = useTranslation("students")
  const [open, setOpen] = useState(false)
  return <Dialog open={open} onOpenChange={setOpen}>
    <DialogTrigger render={<Button variant="outline" />}>
      {t(props.student ? "transferChangeStudent" : "transferSelectStudent")}
    </DialogTrigger>
    <DialogContent showCloseButton={false} className="max-h-[90svh] overflow-y-auto sm:max-w-3xl">
      <DialogHeader>
        <DialogTitle>{t("transferSelectStudent")}</DialogTitle>
        <DialogDescription>{t("transferPickerDescription")}</DialogDescription>
      </DialogHeader>
      {open && <StudentPickerContent {...props} onConfirm={student => {
        props.onConfirm(student)
        setOpen(false)
      }} />}
    </DialogContent>
  </Dialog>
}

function StudentPickerContent({ institutionId, token, student, onConfirm }: Props) {
  const { t } = useTranslation("students")
  const { t: common } = useTranslation()
  const filterId = useId()
  const [tab, setTab] = useState("search")
  const [candidate, setCandidate] = useState(student)
  const [input, setInput] = useState("")
  const [search, setSearch] = useState("")
  const [grade, setGrade] = useState("")
  const [page, setPage] = useState(0)
  const [limit, setLimit] = useState(10)
  const base = `/institutions/${institutionId}/students`
  const levels = useStudentSearchLevels(institutionId, token)
  const params = new URLSearchParams({ status: "active", search, limit: String(limit + 1), offset: String(page * limit) })
  if (grade) params.set("level_id", grade)
  const students = useQuery({
    queryKey: ["transfer-student-search", institutionId, token, search, grade, page, limit],
    enabled: tab === "search",
    queryFn: ({ signal }) => api(`${base}?${params}`, token, z.array(studentSchema), { signal }),
  })
  const profile = useQuery({
    queryKey: ["transfer-student-profile", institutionId, token, candidate?.id],
    enabled: tab === "profile" && !!candidate,
    queryFn: ({ signal }) => api(`${base}/${candidate!.id}/transfer-record`, token, academicRecordSchema, { signal }),
  })

  return <>
    <Tabs value={tab} onValueChange={setTab}>
      <TabsList variant="line">
        <TabsTrigger value="search">{t("studentSearch")}</TabsTrigger>
        {candidate && <TabsTrigger value="profile">{t("transferStudentProfile")}</TabsTrigger>}
      </TabsList>
      <TabsContent value="search">
        <FilterLayout>
          <FilterHeading title={t("studentList")} headingAs="h2" headingVisuallyHidden />
          <form onSubmit={event => { event.preventDefault(); setSearch(input.trim()); setPage(0) }}>
            <FieldGroup className="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]">
              <Field>
                <FieldLabel htmlFor={filterId + "-name"}>{t("searchByName")}</FieldLabel>
                <Input id={filterId + "-name"} type="search" maxLength={100} value={input}
                  onChange={event => setInput(event.target.value)} />
              </Field>
              <Field>
                <FieldLabel htmlFor={filterId + "-grade"}>{t("filterGrade")}</FieldLabel>
                <NativeSelect id={filterId + "-grade"} className="w-full" value={grade}
                  disabled={levels.isPending || levels.isError}
                  onChange={event => { setGrade(event.target.value); setPage(0) }}>
                  <NativeSelectOption value="">{t(levels.isPending ? "loading" : "allGrades")}</NativeSelectOption>
                  {levels.data?.map(level => <NativeSelectOption key={level.id} value={level.id}>{level.name}</NativeSelectOption>)}
                </NativeSelect>
              </Field>
              <Button type="submit" variant="outline">{t("searchButton")}</Button>
            </FieldGroup>
            <StudentRequestError error={levels.error} />
          </form>
          <FilterPanel>
            <FilterResults filterKey={JSON.stringify([search, grade])} limit={limit} page={page + 1} loading={students.isFetching}>
              {students.isPending ? <p role="status" className="p-4">{t("loading")}</p>
                : students.isError ? <div className="p-4"><StudentRequestError error={students.error} /></div>
                : students.data.length ? <ul className="divide-y">
                  {students.data.slice(0, limit).map(row => <li key={row.id}>
                    <Button variant="ghost" className="h-auto w-full justify-start whitespace-normal px-4 py-3 text-left"
                      onClick={() => { setCandidate(row); setTab("profile") }}>{row.display_name}</Button>
                  </li>)}
                </ul> : <p role="status" className="p-4">{t("empty")}</p>}
            </FilterResults>
            <FilterPagination
              limit={limit}
              pageSizes={[10, 20, 50]}
              page={page + 1}
              loading={students.isFetching}
              onLimitChange={size => { setLimit(size); setPage(0) }}
              hasPrevious={page > 0}
              hasNext={(students.data?.length ?? 0) > limit}
              previous={() => setPage(value => Math.max(0, value - 1))}
              next={() => setPage(value => value + 1)}
            />
          </FilterPanel>
        </FilterLayout>
      </TabsContent>
      {candidate && <TabsContent value="profile">
        {profile.isPending ? <p role="status">{t("loading")}</p>
          : profile.isError ? <StudentRequestError error={profile.error} />
          : <AcademicRecord record={profile.data} />}
      </TabsContent>}
    </Tabs>
    <DialogFooter>
      <DialogClose render={<Button variant="outline" />}>{common("actionCancel")}</DialogClose>
      {candidate && <Button disabled={!profile.isSuccess || profile.isError} onClick={() => onConfirm(candidate)}>
        {t("transferConfirmStudent")}
      </Button>}
    </DialogFooter>
  </>
}
