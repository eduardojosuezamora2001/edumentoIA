import { useEffect, useMemo, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { circleMarker, geoJSON, map, tileLayer, type Map } from "leaflet"
import "leaflet/dist/leaflet.css"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { searchCostaRicanPlaces } from "../../services/place-search"
import { districtAt, districts, type MapPoint } from "./institution-territory"

function territoryLayer(code: string, mainlandOnly = false) {
  const area = districts.filter(district => district.code.startsWith(code)
    && (!mainlandOnly || code === "60110" || district.code !== "60110"))
  return geoJSON(area.map(district => district.geometry), {
    interactive: false,
    style: { color: "#087c63", weight: 2, fillOpacity: 0.07 },
  })
}

export default function InstitutionMapPicker({ point, onPick, territory, focus }: {
  point: MapPoint | null
  onPick: (point: MapPoint) => void
  territory: string
  focus: { code: string } | null
}) {
  const { t } = useTranslation("common")
  const container = useRef<HTMLDivElement>(null)
  const mapRef = useRef<Map | null>(null)
  const [initialPoint] = useState(point)
  const [tileError, setTileError] = useState(false)
  const [search, setSearch] = useState("")
  const [term, setTerm] = useState("")
  const area = useMemo(() => districts.filter(district => district.code.startsWith(territory)), [territory])
  const bounds = useMemo(() => territory ? territoryLayer(territory).getBounds() : null, [territory])
  const bbox = bounds?.isValid() ? bounds.toBBoxString() : undefined
  const places = useQuery({
    queryKey: ["institution-place-search", term, bbox],
    queryFn: ({ signal }) => searchCostaRicanPlaces(term, signal, bbox),
    select: results => territory ? results.filter(result => districtAt(result.point, area)) : results,
    enabled: term.length >= 3,
    staleTime: 5 * 60_000,
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  })

  function submitSearch() {
    const value = search.trim()
    if (value.length < 3 || places.isFetching) return
    if (value === term && places.isError) void places.refetch()
    else setTerm(value)
  }

  useEffect(() => {
    if (!container.current) return
    const picker = map(container.current, { scrollWheelZoom: false, worldCopyJump: true, preferCanvas: true })
      .setView(initialPoint ?? [9.95, -84.1], initialPoint ? 16 : 8)
    mapRef.current = picker
    tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).on("loading", () => setTileError(false)).on("tileerror", () => setTileError(true)).addTo(picker)
    picker.on("click", event => {
      const position = event.latlng.wrap()
      onPick([position.lat, position.lng])
    })
    const resize = new ResizeObserver(() => picker.invalidateSize({ pan: false }))
    resize.observe(container.current)
    return () => {
      resize.disconnect()
      picker.remove()
      mapRef.current = null
    }
  }, [initialPoint, onPick])

  useEffect(() => {
    const picker = mapRef.current
    if (!picker || !territory) return
    const layer = territoryLayer(territory).addTo(picker)
    return () => { layer.remove() }
  }, [territory])

  useEffect(() => {
    const picker = mapRef.current
    if (!picker || !focus) return
    if (!focus.code) {
      picker.setView([9.95, -84.1], 8)
      return
    }
    const selectedBounds = territoryLayer(focus.code, true).getBounds()
    if (selectedBounds.isValid()) picker.fitBounds(selectedBounds, { padding: [20, 20], maxZoom: 16 })
  }, [focus])

  useEffect(() => {
    const picker = mapRef.current
    if (!picker || !point) return
    const marker = circleMarker(point, {
      color: "#fff", weight: 3, radius: 9, fillColor: "#087c63", fillOpacity: 1, interactive: false,
    }).addTo(picker)
    return () => { marker.remove() }
  }, [point])

  return <div className="grid w-full min-w-0 grid-cols-1 gap-2">
    <div className="flex items-end gap-2">
      <label className="grid min-w-0 flex-1 gap-1 text-sm">
        {t("institutionLocation.placeSearch")}
        <Input type="search" value={search} maxLength={120} autoComplete="off"
          onChange={event => { setSearch(event.target.value); setTerm("") }}
          onKeyDown={event => {
            if (event.key !== "Enter" || event.nativeEvent.isComposing) return
            event.preventDefault()
            submitSearch()
          }} />
      </label>
      <Button type="button" variant="outline" disabled={search.trim().length < 3 || places.isFetching}
        onClick={submitSearch}>{t("institutionLocation.searchButton")}</Button>
    </div>
    {term && (places.isFetching ? <p role="status">{t("loading")}</p>
      : places.isError ? <p role="alert" className="text-sm">{t("institutionLocation.searchError")}</p>
      : places.data?.length ? <ul className="max-h-44 divide-y overflow-auto rounded-lg border">
        {places.data.map(({ label, point: result }, index) => <li key={`${result.join(",")}:${index}`}>
          <Button type="button" variant="ghost" className="h-auto w-full justify-start whitespace-normal text-left"
            onClick={() => {
              mapRef.current?.setView(result, 16)
              onPick(result)
              setSearch(label)
              setTerm("")
            }}>{label}</Button>
        </li>)}
      </ul> : <p role="status" className="text-sm">{t("institutionLocation.noPlaces")}</p>)}
    <div ref={container} role="region" aria-label={t("institutionLocation.mapLabel")}
      className="isolate h-72 w-full rounded-lg border bg-muted sm:h-80 lg:h-[min(45dvh,28rem)]" />
    {tileError && <p role="status" className="text-sm">{t("institutionLocation.mapError")}</p>}
    <div className="flex flex-wrap gap-2">
      <Button type="button" variant="outline" size="sm" onClick={() => {
        const position = mapRef.current?.getCenter().wrap()
        if (position) onPick([position.lat, position.lng])
      }}>{t("institutionLocation.markCenter")}</Button>
    </div>
  </div>
}
