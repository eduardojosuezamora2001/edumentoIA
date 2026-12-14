import { z } from "zod"

const featureSchema = z.object({
  geometry: z.object({
    type: z.literal("Point"),
    coordinates: z.tuple([z.number().min(-180).max(180), z.number().min(-90).max(90)]),
  }),
  properties: z.object({
    countrycode: z.string(),
    name: z.string().optional(),
    street: z.string().optional(),
    district: z.string().optional(),
    city: z.string().optional(),
    county: z.string().optional(),
    state: z.string().optional(),
  }),
})
const responseSchema = z.object({ features: z.array(z.unknown()) })

export async function searchCostaRicanPlaces(term: string, signal: AbortSignal, bbox?: string) {
  const url = new URL(import.meta.env.VITE_PLACE_SEARCH_URL || "https://photon.komoot.io/api/")
  url.search = new URLSearchParams({ q: term, countrycode: "CR", limit: "6" }).toString()
  if (bbox) url.searchParams.set("bbox", bbox)
  const response = await fetch(url, { signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]) })
  if (!response.ok) throw new Error("Place search failed")

  return responseSchema.parse(await response.json()).features.flatMap(feature => {
    const result = featureSchema.safeParse(feature)
    if (!result.success || result.data.properties.countrycode.toUpperCase() !== "CR") return []
    const { geometry, properties } = result.data
    const [longitude, latitude] = geometry.coordinates
    const label = [...new Set([
      properties.name, properties.street, properties.district,
      properties.city, properties.county, properties.state,
    ].filter(Boolean))].join(", ")
    return label ? [{ label, point: [latitude, longitude] as [number, number] }] : []
  })
}
