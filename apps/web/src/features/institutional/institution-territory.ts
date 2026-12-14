import catalog from "./institution-districts.json"

export type MapPoint = [number, number]
type DistrictGeometry =
  | { type: "Polygon"; coordinates: number[][][] }
  | { type: "MultiPolygon"; coordinates: number[][][][] }
type District = {
  code: string
  name: string
  canton: string
  province: string
  geometry: DistrictGeometry
}

export const districts = catalog.districts as District[]

function options(length: number, parent: string, field: "province" | "canton" | "name") {
  const names = new Map<string, string>()
  for (const district of districts) {
    if (district.code.startsWith(parent)) names.set(district.code.slice(0, length), district[field])
  }
  return [...names].sort(([, a], [, b]) => a.localeCompare(b, "es-CR"))
}

export const provinceOptions = options(1, "", "province")
export const cantonOptions = (province: string) => options(3, province, "canton")
export const districtOptions = (canton: string) => options(5, canton, "name")

function insideRing([latitude, longitude]: MapPoint, ring: number[][]) {
  let inside = false
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [x1, y1] = ring[i]
    const [x2, y2] = ring[j]
    if ((y1 > latitude) !== (y2 > latitude)
      && longitude < (x2 - x1) * (latitude - y1) / (y2 - y1) + x1) inside = !inside
  }
  return inside
}

export function districtAt(point: MapPoint, area = districts) {
  return area.find(({ geometry }) => {
    const polygons = geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates
    return polygons.some(([exterior, ...holes]) => insideRing(point, exterior)
      && !holes.some(hole => insideRing(point, hole)))
  })
}
