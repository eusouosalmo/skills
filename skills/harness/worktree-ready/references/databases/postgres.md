# Postgres adapter

How Postgres does each step of the contract's lifecycle ([../contract.md](../contract.md)). Both runtime templates implement it (`pg` in Node, `Bun.SQL` in Bun).

| Step | How |
| --- | --- |
| Resource | One database per worktree on the shared server: `<prefix>_wt_<id>`. |
| Marker | `COMMENT ON DATABASE <name> IS '<marker>'`, read back with `shobj_description(oid, 'pg_database')`. A clone does not copy the comment, GRANTs or `ALTER DATABASE SET`: write the marker after every create. |
| Name limit | 63 bytes: Postgres truncates longer identifiers with only a NOTICE, so two long names could become one database. |
| Lock | `pg_advisory_lock(hashtext('worktree-ready:<prefix>'))` on the maintenance database `postgres`, held on one connection for the whole verb (a pool hands out other connections: reserve one). Advisory locks are per database, so every caller uses the same one. |
| Make | `CREATE DATABASE <tpl>_wip`, outside any transaction. |
| Read-only template | `ALTER DATABASE <tpl> WITH IS_TEMPLATE true ALLOW_CONNECTIONS false`. Postgres refuses `CREATE DATABASE ... TEMPLATE` while any session is connected to the template; nobody can connect to a finished one, so an open psql or IDE session never blocks a clone. |
| Clone | `CREATE DATABASE <name>_wip TEMPLATE <tpl>`, seconds even with data. Keep the default `WAL_LOG` strategy; `FILE_COPY` costs two checkpoints per clone. |
| Rename | `ALTER DATABASE <a> RENAME TO <b>`. |
| Drop | `ALTER DATABASE <name> WITH IS_TEMPLATE false` (a template cannot be dropped), then `DROP DATABASE IF EXISTS <name> WITH (FORCE)` (Postgres 13 and up, outside a transaction). |
| Server version | `current_setting('server_version_num')`, major = value / 10000, part of the template hash. |
| Shared server | Started from the main checkout (`WT_DB_START`), so every worktree reaches the same compose project; the admin URL is the main checkout's `DATABASE_URL` with the database swapped for `postgres`. |

## Fallback: schema per worktree

When the role cannot `CREATE DATABASE` and the ORM takes the schema from env (`?schema=`, `search_path`): schema `wt_<id>`, marker as `COMMENT ON SCHEMA`. No clone exists for a schema, so setup runs `WT_MIGRATE` and `WT_SEED` each time (slower setup, lighter at runtime); extensions stay per database.
