import type { ReactNode } from "react"
import { Badge } from "@workspace/ui/components/badge"

const tones = new Map<string, "success" | "warning" | "destructive">([
  ["active", "success"], ["approved", "success"], ["accepted", "success"],
  ["executed", "success"], ["present", "success"],
  ["pending", "warning"], ["pending_setup", "warning"], ["requested", "warning"],
  ["submitted", "warning"], ["awaiting_review", "warning"], ["late", "warning"],
  ["suspended", "warning"],
  ["rejected", "destructive"], ["dismissed", "destructive"], ["revoked", "destructive"],
  ["failed", "destructive"], ["absent", "destructive"],
])

export function StatusBadge({ status, children }: { status: string; children: ReactNode }) {
  return <Badge variant={tones.get(status) ?? "outline"}>{children}</Badge>
}
