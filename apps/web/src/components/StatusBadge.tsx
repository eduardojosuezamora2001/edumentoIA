import type { ReactNode } from "react"
import { Badge } from "@workspace/ui/components/badge"

const tones = new Map<string, "success" | "warning" | "destructive">([
  ["active", "success"], ["approved", "success"], ["accepted", "success"],
  ["executed", "success"], ["completed", "success"], ["present", "success"],
  ["pending", "warning"], ["pending_setup", "warning"], ["requested", "warning"],
  ["submitted", "warning"], ["awaiting_review", "warning"], ["awaiting_guardian_confirmation", "warning"], ["late", "warning"],
  ["suspended", "warning"],
  ["conduct_warning", "warning"],
  ["rejected", "destructive"], ["dismissed", "destructive"], ["revoked", "destructive"],
  ["failed", "destructive"], ["absent", "destructive"], ["conduct_failed", "destructive"],
  ["conduct_passed", "success"],
])

export function StatusBadge({ status, children }: { status: string; children: ReactNode }) {
  return <Badge variant={tones.get(status) ?? "outline"}>{children}</Badge>
}
