// Project hook: which env files a worktree gets and which values change.
// wt.ts calls it after the database and the ports are ready. The example below is an API in
// apps/api (Bun loads its .env) and a web app in apps/web: adapt the paths and keys to the
// project. Secrets come from the main checkout's files, never from this file.

import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { setEnv } from "./lib";

/** Files this hook writes; teardown removes them. */
export const writtenFiles = ["apps/api/.env", "apps/web/.env.local"];

const read = (path: string): string | null => (existsSync(path) ? readFileSync(path, "utf8") : null);

export type EnvInput = {
  mainRoot: string;
  wtRoot: string;
  host: string;
  ports: Record<string, number>;
  databaseUrl: string;
  state: Record<string, string>;
};

/** The worktree's env: the main checkout's files (or the examples), isolated values rewritten. */
export function writeEnv({ mainRoot, wtRoot, host, ports, databaseUrl, state }: EnvInput): { api: string; web: string } {
  // What the browser opens uses the worktree's host, so cookies stay apart. What a server calls
  // uses plain localhost: some runtimes (workerd) do not resolve *.localhost.
  const api = `http://localhost:${ports.api}`;
  const web = `http://${host}.localhost:${ports.web}`;

  const apiBase =
    read(join(wtRoot, "apps/api/.env")) ??
    read(join(mainRoot, "apps/api/.env")) ??
    read(join(wtRoot, "apps/api/.env.example")) ??
    "";
  writeFileSync(
    join(wtRoot, "apps/api/.env"),
    setEnv(apiBase, { DATABASE_URL: databaseUrl, PORT: String(ports.api), WEB_ORIGIN: web, ...state }),
  );

  // A file the web app's dev config reads for its port and API address, only when it exists.
  writeFileSync(
    join(wtRoot, "apps/web/.env.local"),
    setEnv("# Written by scripts/worktree (wt:setup). Removed by wt:teardown.\n", {
      WT_WEB_PORT: String(ports.web),
      API_URL: api,
    }),
  );

  return { api, web };
}
