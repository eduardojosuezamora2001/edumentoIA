import { z } from "zod"

export const previewSchema = z.object({
  kept: z.array(z.guid()),
  added: z.array(z.guid()),
  closed: z.array(z.guid()),
  conflicts: z.array(z.string()),
})
