import { z } from 'zod'

const DEFAULT_MAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'

const EnvSchema = z.object({
  VITE_API_BASE_URL: z.url(),
  VITE_MAP_STYLE_URL: z.url().default(DEFAULT_MAP_STYLE_URL),
})

export type Env = {
  apiBaseUrl: string
  mapStyleUrl: string
}

export function parseEnv(source: Record<string, unknown>): Env {
  const result = EnvSchema.safeParse(source)
  if (!result.success) {
    throw new Error(`Invalid environment configuration:\n${z.prettifyError(result.error)}`)
  }
  return {
    apiBaseUrl: result.data.VITE_API_BASE_URL.replace(/\/+$/, ''),
    mapStyleUrl: result.data.VITE_MAP_STYLE_URL,
  }
}

export const env = parseEnv(import.meta.env)
