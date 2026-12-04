import { useQuery, type QueryKey } from "@tanstack/react-query"
import { useState } from "react"

export type CursorPage<T> = { items: T[]; next_cursor: string | null }

type PageRequest = { cursor: string | null; limit: number; signal: AbortSignal }

export function useCursorPage<T>(
  key: QueryKey,
  limit: number,
  fetchPage: (request: PageRequest) => Promise<CursorPage<T>>,
) {
  const scope = JSON.stringify([key, limit])
  const [navigation, setNavigation] = useState({ scope, history: [null] as (string | null)[] })
  const history = navigation.scope === scope ? navigation.history : [null]
  if (navigation.scope !== scope) setNavigation({ scope, history })
  const cursor = history.at(-1) ?? null
  const query = useQuery({
    queryKey: [...key, limit, cursor],
    queryFn: ({ signal }) => fetchPage({ cursor, limit, signal }),
  })
  const nextCursor = query.data?.next_cursor

  return {
    query,
    page: history.length,
    hasPrevious: history.length > 1,
    hasNext: Boolean(nextCursor),
    previous: () => setNavigation(current => current.scope === scope && current.history.length > 1 ? { scope, history: current.history.slice(0, -1) } : current),
    next: () => {
      if (nextCursor) {
        setNavigation(current => current.scope === scope && current.history.at(-1) === cursor ? { scope, history: [...current.history, nextCursor] } : current)
      }
    },
  }
}
