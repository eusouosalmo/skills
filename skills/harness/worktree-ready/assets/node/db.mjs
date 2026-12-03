// Postgres side of the worktree contract: admin connection, server-wide lock, marked databases.

import { createRequire } from 'node:module';
import { join } from 'node:path';

const ident = (name) => `"${name.replace(/"/g, '""')}"`;
const literal = (text) => `'${text.replace(/'/g, "''")}'`;

function pgModule(depsDir) {
  const require = createRequire(join(depsDir, 'package.json'));
  try {
    return require('pg');
  } catch {
    throw new Error("the pg module is missing: install the project's dependencies first");
  }
}

/**
 * Connects to the maintenance database, starts the server once if it does not answer,
 * holds the server-wide lock for `lockKey` and always closes the connection.
 */
export async function withAdmin({ depsDir, url, lockKey, startServer }, fn) {
  const { Client } = pgModule(depsDir);
  let client;
  for (let attempt = 0; !client; attempt++) {
    const candidate = new Client({ connectionString: url });
    try {
      await candidate.connect();
      client = candidate;
    } catch (error) {
      await candidate.end().catch(() => {});
      if (attempt === 0) startServer();
      if (attempt >= 30) throw new Error(`the database server did not answer: ${error.message}`);
      await new Promise((r) => setTimeout(r, 1000));
    }
  }
  try {
    // Advisory locks belong to one database: every caller takes it on the same maintenance database.
    await client.query('SELECT pg_advisory_lock(hashtext($1))', [lockKey]);
    return await fn(new Db(client));
  } finally {
    await client.end();
  }
}

class Db {
  constructor(client) {
    this.client = client;
  }

  async list() {
    const { rows } = await this.client.query(
      `SELECT datname AS name, datistemplate AS "isTemplate",
              shobj_description(oid, 'pg_database') AS comment
         FROM pg_database`
    );
    return rows;
  }

  async find(name) {
    return (await this.list()).find((d) => d.name === name) ?? null;
  }

  async serverVersion() {
    const { rows } = await this.client.query(`SELECT current_setting('server_version_num') AS v`);
    return rows[0].v;
  }

  async create(name, { template, marker }) {
    const from = template ? ` TEMPLATE ${ident(template)}` : '';
    await this.client.query(`CREATE DATABASE ${ident(name)}${from}`);
    // CREATE DATABASE cannot run in a transaction and a clone does not copy the comment:
    // the marker goes on right after, while the database still has its _wip name.
    await this.setMarker(name, marker);
  }

  async rename(from, to) {
    await this.client.query(`ALTER DATABASE ${ident(from)} RENAME TO ${ident(to)}`);
  }

  async setMarker(name, marker) {
    await this.client.query(`COMMENT ON DATABASE ${ident(name)} IS ${literal(marker)}`);
  }

  /** Nobody can connect to a finished template, so an open session never blocks a clone. */
  async markTemplate(name) {
    await this.client.query(
      `ALTER DATABASE ${ident(name)} WITH IS_TEMPLATE true ALLOW_CONNECTIONS false`
    );
  }

  async drop(name) {
    await this.client.query(`ALTER DATABASE ${ident(name)} WITH IS_TEMPLATE false`).catch(() => {});
    await this.client.query(`DROP DATABASE IF EXISTS ${ident(name)} WITH (FORCE)`);
  }
}
