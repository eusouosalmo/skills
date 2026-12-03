// Project hook: which env files a worktree gets and which values change.
// Owned by the team; wt.mjs calls it after the database and ports are ready.
// Example below: an API in backend/ (dotenv) and a Vite app in frontend/. Adapt the paths and keys
// to the project; secrets come from the main checkout's files, never from this file.

import { copyFileSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { setEnv } from './lib.mjs';

/** Files this hook writes; teardown removes them. */
export const writtenFiles = ['backend/.env', 'frontend/.env', 'frontend/.env.development.local'];

const read = (path) => (existsSync(path) ? readFileSync(path, 'utf8') : null);

/**
 * @param {object} ctx
 * @param {string} ctx.mainRoot  main checkout
 * @param {string} ctx.wtRoot    this worktree
 * @param {string} ctx.host      e.g. f5-filtro (the browser opens http://f5-filtro.localhost:<port>)
 * @param {{backend:number, frontend:number}} ctx.ports
 * @param {string} ctx.databaseUrl
 * @param {Record<string,string>} ctx.state  WT_* values to record
 */
export function writeEnv({ mainRoot, wtRoot, host, ports, databaseUrl, state }) {
  const api = `http://${host}.localhost:${ports.backend}`;
  const web = `http://${host}.localhost:${ports.frontend}`;

  // Backend: the main checkout's .env (secrets included), with the isolated values replaced.
  const backendBase =
    read(join(wtRoot, 'backend/.env')) ??
    read(join(mainRoot, 'backend/.env')) ??
    read(join(wtRoot, 'backend/.env.example')) ??
    '';
  writeFileSync(
    join(wtRoot, 'backend/.env'),
    setEnv(backendBase, {
      PORT: String(ports.backend),
      DATABASE_URL: databaseUrl,
      BETTER_AUTH_URL: api,
      CORS_ORIGIN: web,
      APP_URL: web,
      // A cookie domain would share the session across *.localhost; host-only keeps it per worktree.
      COOKIE_DOMAIN: null,
      ...state,
    })
  );

  // Frontend: keep the main checkout's .env, override in .env.development.local (Vite's highest priority).
  const frontendMainEnv = join(mainRoot, 'frontend/.env');
  if (existsSync(frontendMainEnv) && !existsSync(join(wtRoot, 'frontend/.env'))) {
    copyFileSync(frontendMainEnv, join(wtRoot, 'frontend/.env'));
  }
  writeFileSync(
    join(wtRoot, 'frontend/.env.development.local'),
    setEnv('# Written by scripts/worktree (wt:setup). Removed by wt:teardown.\n', {
      VITE_API_URL: `${api}/api/v1`,
      VITE_APP_URL: web,
      VITE_LANDING_URL: web,
      WT_FRONTEND_PORT: String(ports.frontend),
    })
  );

  return { api, web };
}
