/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Sentry DSN for browser error reporting; read at build time. Unset = no Sentry. */
  readonly VITE_SENTRY_DSN?: string;
  /** Address of the game server for phones and TV. vite.config.ts sets the default. */
  readonly VITE_API_URL: string;
}
