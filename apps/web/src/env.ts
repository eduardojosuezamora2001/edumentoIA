import { z } from "zod"

export const env = z.object({
  VITE_API_URL: z.url().default("http://localhost:8000"),
  VITE_SUPABASE_URL: z.url().optional(),
  VITE_SUPABASE_PUBLISHABLE_KEY: z.string().min(1).optional(),
}).parse(import.meta.env)
