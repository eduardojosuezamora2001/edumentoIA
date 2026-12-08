import { useId, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { api } from "../../services/http"
import { StudentRequestError } from "./AcademicRecord"

export const centerSchema = z.object({
  id: z.guid(), name: z.string(), institution_type: z.string(), official_code: z.string().nullable(),
  jurisdiction: z.string().nullable(), map_coordinates: z.string().nullable(),
})
export type TransferCenter = z.infer<typeof centerSchema>

type Props = {
  path: string
  token: string
  center: TransferCenter | null
  onConfirm: (center: TransferCenter) => void
}

export function TransferCenterPicker({ path, token, center, onConfirm }: Props) {
  const { t } = useTranslation("students")
  const [open, setOpen] = useState(false)
  return <Dialog open={open} onOpenChange={setOpen}>
    <DialogTrigger render={<Button variant="outline" />}>
      {t(center ? "transferChangeCenter" : "transferSelectCenter")}
    </DialogTrigger>
    <DialogContent showCloseButton={false} className="max-h-[90svh] overflow-y-auto sm:max-w-3xl">
      <DialogHeader>
        <DialogTitle>{t("transferDestinationStep")}</DialogTitle>
        <DialogDescription>{t("transferCenterPickerDescription")}</DialogDescription>
      </DialogHeader>
      {open && <CenterPickerContent path={path} token={token} center={center} onConfirm={selected => {
        onConfirm(selected)
        setOpen(false)
      }} />}
    </DialogContent>
  </Dialog>
}

function CenterPickerContent({ path, token, center, onConfirm }: Props) {
  const { t } = useTranslation("students")
  const { t: common } = useTranslation()
  const inputId = useId()
  const [tab, setTab] = useState("search")
  const [candidate, setCandidate] = useState(center)
  const [input, setInput] = useState("")
  const [search, setSearch] = useState("")
  const [page, setPage] = useState(0)
  const [limit, setLimit] = useState(10)
  const centers = useQuery({
    queryKey: [path, token, "destinations", search],
    queryFn: ({ signal }) => api(`${path}/destinations?search=${encodeURIComponent(search)}`, token, z.array(centerSchema), { signal }),
  })
  return <>
    <Tabs value={tab} onValueChange={setTab}>
      <TabsList variant="line">
        <TabsTrigger value="search">{t("transferSearchCenters")}</TabsTrigger>
        {candidate && <TabsTrigger value="details">{t("transferCenterDetails")}</TabsTrigger>}
      </TabsList>
      <TabsContent value="search">
        <FilterLayout>
          <FilterHeading title={t("transferSearchCenters")} headingAs="h2" headingVisuallyHidden />
          <form onSubmit={event => { event.preventDefault(); setSearch(input.trim()); setPage(0) }}>
            <FieldGroup className="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
              <Field>
                <FieldLabel htmlFor={inputId}>{t("transferSearchCenter")}</FieldLabel>
                <Input id={inputId} type="search" value={input} maxLength={100} onChange={event => setInput(event.target.value)} />
              </Field>
              <Button type="submit" variant="outline">{t("searchButton")}</Button>
            </FieldGroup>
          </form>
          <FilterPanel>
            <FilterResults filterKey={search} limit={limit} page={page + 1} loading={centers.isFetching}>
              {centers.isPending ? <p role="status" className="p-4">{t("loading")}</p>
                : centers.isError ? <div className="p-4"><StudentRequestError error={centers.error} /></div>
                : centers.data.length ? <ul className="divide-y">
                  {centers.data.slice(page * limit, (page + 1) * limit).map(row => <li key={row.id}>
                    <Button variant="ghost" className="h-auto w-full justify-start whitespace-normal px-4 py-3 text-left"
                      onClick={() => { setCandidate(row); setTab("details") }}>
                      <span className="grid gap-1">
                        <span>{row.name}</span>
                        {row.official_code && <span className="text-xs text-muted-foreground">{row.official_code}</span>}
                      </span>
                    </Button>
                  </li>)}
                </ul> : <p role="status" className="p-4">{t("transferNoCenters")}</p>}
            </FilterResults>
            <FilterPagination
              limit={limit}
              pageSizes={[10, 20, 50]}
              page={page + 1}
              loading={centers.isFetching}
              onLimitChange={size => { setLimit(size); setPage(0) }}
              hasPrevious={page > 0}
              hasNext={(centers.data?.length ?? 0) > (page + 1) * limit}
              previous={() => setPage(value => Math.max(0, value - 1))}
              next={() => setPage(value => value + 1)}
            />
          </FilterPanel>
        </FilterLayout>
      </TabsContent>
      {candidate && <TabsContent value="details">
        <div className="rounded-lg border bg-card p-4"><CenterCard center={candidate} /></div>
      </TabsContent>}
    </Tabs>
    <DialogFooter>
      <DialogClose render={<Button variant="outline" />}>{common("actionCancel")}</DialogClose>
      {candidate && <Button onClick={() => onConfirm(candidate)}>{t("transferConfirmCenter")}</Button>}
    </DialogFooter>
  </>
}

export function CenterCard({ center }: { center: TransferCenter }) {
  const { t } = useTranslation("students")
  const [lat, lon] = center.map_coordinates?.split(",") ?? []
  const references = [center.official_code, center.jurisdiction].filter(Boolean)
  return <div className="grid gap-1 text-sm">
    <strong>{center.name}</strong>
    {references.length > 0 && <span>{references.join(" · ")}</span>}
    {lat && lon ? <a className="text-primary underline" target="_blank" rel="noreferrer"
      href={`https://www.openstreetmap.org/?mlat=${encodeURIComponent(lat)}&mlon=${encodeURIComponent(lon)}#map=16/${encodeURIComponent(lat)}/${encodeURIComponent(lon)}`}>
      {t("transferMap")}
    </a> : <span className="text-muted-foreground">{t("transferNoLocation")}</span>}
  </div>
}
