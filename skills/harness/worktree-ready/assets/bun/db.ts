// Postgres side of the worktree contract: admin connection, server-wide lock, marked databases.
// Bun.SQL as the Postgres driver (Bun.SQL also speaks MySQL and SQLite; this adapter is Postgres).

import { SQL } from "bun";

const ident = (name: string): string => `"${name.replace(/"/g, '""')}"`;
const literal = (text: string): string => `'${text.replace(/'/g, "''")}'`;

export type DatabaseRow = { name: string; isTemplate: boolean; comment: string | null };

type Reserved = Awaited<ReturnType<SQL["reserve"]>>;

export class Db {
  constructor(private readonly conn: Reserved) {}

  async list(): Promise<DatabaseRow[]> {
    return (await this.conn.unsafe(
      `SELECT datname AS name, datistemplate AS "isTemplate",
              shobj_description(oid, 'pg_database') AS comment
         FROM pg_database`,
    )) as DatabaseRow[];
  }

  async find(name: string): Promise<DatabaseRow | null> {
    return (await this.list()).find((d) => d.name === name) ?? null;
  }

  async serverVersion(): Promise<string> {
    const rows = (await this.conn.unsafe(`SELECT current_setting('server_version_num') AS v`)) as {
      v: string;
    }[];
    return rows[0]?.v ?? "0";
  }

  async create(name: string, options: { template?: string; marker: string }): Promise<void> {
    const from = options.template ? ` TEMPLATE ${ident(options.template)}` : "";
    await this.conn.unsafe(`CREATE DATABASE ${ident(name)}${from}`);
    // CREATE DATABASE cannot run in a transaction and a clone does not copy the comment:
    // the marker goes on right after, while the database still has its _wip name.
    await this.setMarker(name, options.marker);
  }

  async setMarker(name: string, marker: string): Promise<void> {
    await this.conn.unsafe(`COMMENT ON DATABASE ${ident(name)} IS ${literal(marker)}`);
  }

  async rename(from: string, to: string): Promise<void> {
    await this.conn.unsafe(`ALTER DATABASE ${ident(from)} RENAME TO ${ident(to)}`);
  }

  /** Nobody can connect to a finished template, so an open session never blocks a clone. */
  async markTemplate(name: string): Promise<void> {
    await this.conn.unsafe(
      `ALTER DATABASE ${ident(name)} WITH IS_TEMPLATE true ALLOW_CONNECTIONS false`,
    );
  }

  async drop(name: string): Promise<void> {
    await this.conn.unsafe(`ALTER DATABASE ${ident(name)} WITH IS_TEMPLATE false`).catch(() => {});
    await this.conn.unsafe(`DROP DATABASE IF EXISTS ${ident(name)} WITH (FORCE)`);
  }
}

/**
 * Connects to the maintenance database, starts the server once if it does not answer,
 * holds the server-wide lock for `lockKey` on one reserved connection and always closes it.
 */
export async function withAdmin<T>(
  options: { url: string; lockKey: string; startServer: () => void },
  fn: (db: Db) => Promise<T>,
): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    const sql = new SQL(options.url, { max: 1 });
    let conn: Reserved | undefined;
    try {
      conn = await sql.reserve();
    } catch (error) {
      await sql.close().catch(() => {});
      if (attempt === 0) options.startServer();
      if (attempt >= 30)
        throw new Error(`the database server did not answer: ${(error as Error).message}`);
      await Bun.sleep(1000);
      continue;
    }
    try {
      // Advisory locks belong to one database: every caller takes it on the same maintenance database.
      await conn`SELECT pg_advisory_lock(hashtext(${options.lockKey}))`;
      return await fn(new Db(conn));
    } finally {
      conn.release();
      await sql.close();
    }
  }
}
