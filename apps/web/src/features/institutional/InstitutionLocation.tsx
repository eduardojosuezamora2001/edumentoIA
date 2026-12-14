import { lazy, Suspense, useCallback, useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { Button } from "@workspace/ui/components/button"
import { cantonOptions, districtAt, districtOptions, provinceOptions, type MapPoint } from "./institution-territory"

const InstitutionMapPicker = lazy(() => import("./InstitutionMapPicker"))
const institutionTypes = ["school", "college", "technical_college"] as const
export const institutionTypeInput = z.enum(institutionTypes)

export function InstitutionTypeField() {
  const { t } = useTranslation("common")
  return <label className="grid gap-1 text-sm">
    {t("institutionType")}
    <NativeSelect name="institution_type" required defaultValue="" className="w-full">
      <NativeSelectOption value="" disabled>{t("institutionLocation.selectArea")}</NativeSelectOption>
      {institutionTypes.map(type => <NativeSelectOption key={type} value={type}>{t(`institutionTypes.${type}`)}</NativeSelectOption>)}
    </NativeSelect>
  </label>
}

const locationFields = ["province", "canton", "district", "map_coordinates"] as const
export const centerDetailsSchema = z.object({
  id: z.guid(),
  name: z.string(),
  institution_type: z.string(),
  official_code: z.string().nullable(),
  province: z.string().nullable(),
  canton: z.string().nullable(),
  district: z.string().nullable(),
  map_coordinates: z.string().nullable(),
})

export function readInstitutionLocation(field: (name: string) => string) {
  return Object.fromEntries(locationFields.map(name => [name, field(name).trim() || null]))
}

function mapsUrl(query: string) {
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`
}

export function InstitutionRegistrationTabs({ children }: { children: ReactNode }) {
  const { t } = useTranslation("common")
  const [tab, setTab] = useState("details")
  const [point, setPoint] = useState<MapPoint | null>(null)
  const [territory, setTerritory] = useState("")
  const [focus, setFocus] = useState<{ code: string } | null>(null)
  const [unmatched, setUnmatched] = useState(false)
  const pickPoint = useCallback((value: MapPoint) => {
    setPoint(value)
    const match = districtAt(value)
    setUnmatched(!match)
    setTerritory(match?.code ?? "")
    setFocus(null)
  }, [])
  const province = territory.slice(0, 1)
  const canton = territory.slice(0, 3)
  const cantons = province ? cantonOptions(province) : []
  const districts = canton.length === 3 ? districtOptions(canton) : []
  const selectTerritory = (value: string) => {
    setTerritory(value)
    setFocus({ code: value })
    setUnmatched(false)
  }
  const coordinates = point?.map(value => value.toFixed(6)).join(",") ?? ""
  return <Tabs value={tab} onValueChange={setTab} className="min-w-0 sm:col-span-2">
    <TabsList>
      <TabsTrigger value="details">{t("institutionLocation.details")}</TabsTrigger>
      <TabsTrigger value="location">{t("institutionLocation.title")}</TabsTrigger>
    </TabsList>
    <TabsContent value="details" keepMounted className="space-y-4"
      onInvalidCapture={event => {
        if (tab === "details") return
        const field = event.target
        event.preventDefault()
        setTab("details")
        if (field instanceof HTMLElement) requestAnimationFrame(() => field.focus())
      }}>
      {children}
    </TabsContent>
    <TabsContent value="location" keepMounted className="grid min-w-0 grid-cols-1 gap-3">
      <div className="grid gap-3 sm:grid-cols-3">
        <TerritorySelect field="province" code={province} options={provinceOptions} onChange={selectTerritory} />
        <TerritorySelect field="canton" code={canton.length === 3 ? canton : ""} options={cantons} disabled={!province}
          onChange={value => selectTerritory(value || province)} />
        <TerritorySelect field="district" code={territory.length === 5 ? territory : ""} options={districts} disabled={canton.length !== 3}
          onChange={value => selectTerritory(value || canton)} />
      </div>
      <input type="hidden" name="map_coordinates" value={coordinates} />
      {tab === "location" && <Suspense fallback={<p role="status">{t("loading")}</p>}>
        <InstitutionMapPicker point={point} onPick={pickPoint} territory={territory} focus={focus} />
      </Suspense>}
      {unmatched && <p role="status" className="text-sm">{t("institutionLocation.manualTerritory")}</p>}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p role="status" className="text-sm text-muted-foreground">
          {point ? `${t("institutionLocation.map_coordinates")}: ${coordinates}` : t("institutionLocation.pickPoint")}
        </p>
        {point && <Button type="button" variant="ghost" size="sm" onClick={() => { setPoint(null); setUnmatched(false) }}>{t("institutionLocation.clearPoint")}</Button>}
      </div>
    </TabsContent>
  </Tabs>
}

function TerritorySelect({ field, code, options, disabled, onChange }: {
  field: "province" | "canton" | "district"
  code: string
  options: [string, string][]
  disabled?: boolean
  onChange: (code: string) => void
}) {
  const { t } = useTranslation("common")
  return <label className="grid min-w-0 gap-1 text-sm">
    {t(`institutionLocation.${field}`)}
    <NativeSelect className="w-full" value={code} disabled={disabled} onChange={event => onChange(event.target.value)}>
    <NativeSelectOption value="">{t("institutionLocation.selectArea")}</NativeSelectOption>
      {options.map(([id, name]) => <NativeSelectOption key={id} value={id}>{name}</NativeSelectOption>)}
    </NativeSelect>
    <input type="hidden" name={field} value={options.find(([id]) => id === code)?.[1] ?? ""} />
  </label>
}

export function InstitutionDetails({ center }: { center: z.infer<typeof centerDetailsSchema> }) {
  const { t } = useTranslation("common")
  const rows = [
    [t("institutionType"), center.institution_type],
    [t("territorial.officialCode"), center.official_code],
    ...locationFields.slice(0, 3).map(name => [t(`institutionLocation.${name}`), center[name]]),
  ]
  return <section className="grid gap-2 rounded-lg border p-3">
    <h3 className="font-medium">{center.name}</h3>
    <dl className="grid gap-1 text-sm">
      {rows.filter(([, value]) => value).map(([label, value]) => <div key={label} className="flex flex-wrap gap-x-2">
        <dt className="text-muted-foreground">{label}</dt><dd>{value}</dd>
      </div>)}
    </dl>
    {center.map_coordinates ? <a className="w-fit underline underline-offset-4" href={mapsUrl(center.map_coordinates)} target="_blank" rel="noopener noreferrer">
      {t("institutionLocation.openMaps")}
    </a> : <p className="text-sm text-muted-foreground">{t("institutionLocation.noPin")}</p>}
  </section>
}
