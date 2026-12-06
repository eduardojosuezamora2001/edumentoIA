import { z } from "zod"

export const env = z.object({
  VITE_API_URL: z.url().default("http://localhost:8000"),
  VITE_SUPABASE_URL: z.url().optional(),
}).parse(import.meta.env)
