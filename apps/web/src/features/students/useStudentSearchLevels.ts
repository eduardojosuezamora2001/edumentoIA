import { useQuery } from "@tanstack/react-query"
import { z } from "zod"
import { api } from "../../services/http"

export function useStudentSearchLevels(institutionId?: string, token?: string) {
  const base = `/institutions/${institutionId}`
  return useQuery({
    queryKey: ["student-search-levels", institutionId, token], enabled: !!institutionId && !!token,
    queryFn: async ({ signal }) => {
      const schema = z.array(z.object({ id: z.guid(), name: z.string() }))
      const all: z.infer<typeof schema> = []
      for (let offset = 0; ; offset += 100) {
        const batch = await api(`${base}/academic/levels?limit=100&offset=${offset}`, token!, schema, { signal })
        all.push(...batch)
        if (batch.length < 100) return all
      }
    },
  })
}
