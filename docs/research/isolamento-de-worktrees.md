# Isolamento de worktrees para agentes em paralelo: banco, portas e teardown

Resumo: o git dá a cada worktree uma cópia do código e nada mais. Banco, portas, cookies, Redis, containers e `.env` continuam compartilhados, e é aí que os relatos da comunidade mostram as falhas. A peça central do desenho que planejamos (um banco por worktree clonado de um `TEMPLATE` do Postgres cujo nome vem de um hash das migrations e do seed) tem respaldo direto na doc do Postgres e já existe em bibliotecas de teste (pgtestdb, IntegreSQL, Django, testcontainers-go) e em pelo menos uma ferramenta pequena para worktrees (worktree-pg). O ponto mais fraco não é o setup, é o teardown: Cursor e Codex apagam worktrees sozinhos e não têm hook de remoção, o Claude Code não roda `WorktreeRemove` para worktrees de subagent, o Orca só roda o archive com `--run-hooks`, e o git não tem hook de remoção. Por isso o `check`/`gc` que reconcilia recursos com `git worktree list` é obrigatório, não opcional. Três ajustes concretos saem da pesquisa: o nome do template não pode usar um SHA-256 inteiro (passa de 63 bytes e o Postgres trunca só com NOTICE), o lock consultivo tem que ser tomado sempre no mesmo banco de manutenção (advisory locks são por banco), e porta por hash precisa de sondagem e registro, porque hash sozinho colide.

Pesquisa feita em 2026-12-03, só leitura, para o desenho da skill de isolamento de worktrees. A doc "current" do Postgres já é a versão 19 (lançada em 2026-11-19); nada nas notas da 19 muda `CREATE DATABASE`, templates, advisory locks ou `NAMEDATALEN`. Complementa [guardrails-e-modo-afk.md](guardrails-e-modo-afk.md) (seção 3.11, worktrees do Claude Code como isolamento de arquivos) e [fabrica-de-software.md](fabrica-de-software.md) (um worktree ou sandbox por run).

## Sumário

1. [Método e níveis de confiança](#1-método-e-níveis-de-confiança)
2. [Postgres: CREATE DATABASE com TEMPLATE](#2-postgres-create-database-com-template)
3. [Schema por worktree e suas armadilhas](#3-schema-por-worktree-e-suas-armadilhas)
4. [Ferramentas e produtos de banco por branch](#4-ferramentas-e-produtos-de-banco-por-branch)
5. [Gerenciadores de worktree e seus hooks](#5-gerenciadores-de-worktree-e-seus-hooks)
6. [Portas, hostnames e cookies](#6-portas-hostnames-e-cookies)
7. [Docker Compose e Redis](#7-docker-compose-e-redis)
8. [O que os praticantes relatam](#8-o-que-os-praticantes-relatam)
9. [O que sugere um desenho diferente e lacunas](#9-o-que-sugere-um-desenho-diferente-e-lacunas)
10. [O que isso muda na skill](#10-o-que-isso-muda-na-skill)
11. [Fontes](#11-fontes)

## 1. Método e níveis de confiança

Três frentes em paralelo: (a) a doc oficial do Postgres e o código-fonte (`dbcommands.c`, `procarray.c`, `scansup.c`) e os READMEs e o código de pgtestdb, IntegreSQL, testcontainers-go, Django, Rails e Laravel; (b) a doc oficial ou o código de cada gerenciador de worktree (Conductor, Orca, Claude Code, Cursor, Codex, gtr, worktrunk, wtp, rabi, gwq, vibe-kanban, container-use, git); (c) RFCs, docs do Docker, Redis, portless, Caddy, Traefik e kernel Linux, mais relatos de praticantes. Páginas lidas em 2026-12-03.

Níveis, como nas outras notas:

- **confirmado:** doc oficial, especificação ou código-fonte da própria ferramenta.
- **convenção:** várias fontes independentes fazem igual.
- **relato:** um autor afirma ou um repositório faz. Blog, fórum, issue e projeto pequeno entram aqui, mesmo quando são detalhados.

## 2. Postgres: CREATE DATABASE com TEMPLATE

### 2.1 O template não pode ter sessões

- **O que é:** "no other sessions can be connected to the template database while it is being copied. `CREATE DATABASE` will fail if any other connection exists when it starts; otherwise, new connections to the template database are locked out until `CREATE DATABASE` completes."
- **Detalhe do código:** antes de falhar, `CountOtherDBBackends` tenta de novo até 50 vezes com 100 ms entre tentativas (5 s no total) e manda SIGTERM a workers de autovacuum no banco de origem. O erro é SQLSTATE 55006, `source database "%s" is being accessed by other users`. Nome já existente dá 42P04 (`database "%s" already exists`), útil para detectar corrida.
- **Consequência:** o template precisa ser um banco à parte em que ninguém conecta, nunca o banco de dev do checkout principal. Um psql ou uma IDE aberta no template bloqueia todos os clones.
- **Fonte:** [CREATE DATABASE](https://www.postgresql.org/docs/current/sql-createdatabase.html), [Template Databases](https://www.postgresql.org/docs/current/manage-ag-templatedbs.html), `src/backend/commands/dbcommands.c` e `src/backend/storage/ipc/procarray.c` em [postgres/postgres](https://github.com/postgres/postgres).
- **Confiança:** confirmado.

### 2.2 is_template, allow_connections e quem pode clonar

- `IS_TEMPLATE true`: "this database can be cloned by any user with `CREATEDB` privileges; if false (the default), then only superusers or the owner of the database can clone it."
- `ALLOW_CONNECTIONS false`: "no one can connect to this database". Só dono ou superusuário mudam. A flag não derruba sessões já abertas. O `template0` vem com `datallowconn = false` e é clonado normalmente, então marcar o template pronto com `ALLOW_CONNECTIONS false` impede que uma IDE trave os clones.
- Criar banco exige superusuário ou `CREATEDB`.
- Template com `datistemplate = true` não pode ser dropado (`cannot drop a template database`): é preciso `ALTER DATABASE x IS_TEMPLATE false` antes.
- **Fonte:** [CREATE DATABASE](https://www.postgresql.org/docs/current/sql-createdatabase.html), [ALTER DATABASE](https://www.postgresql.org/docs/current/sql-alterdatabase.html), [Template Databases](https://www.postgresql.org/docs/current/manage-ag-templatedbs.html), `dbcommands.c`.
- **Confiança:** confirmado.

### 2.3 O que o clone não leva

- "Database-level configuration parameters (set via ALTER DATABASE) and database-level permissions (set via GRANT) are not copied from the template database."
- Comentários também não: a doc não diz, mas o código não copia comentários compartilhados no `createdb` e o `dropdb` chama `DeleteSharedComments`. O comentário de banco mora em `pg_shdescription`, chaveado pelo OID, então o clone nasce sem comentário.
- **Consequência:** depois de cada clone, reaplicar `ALTER DATABASE ... SET`, `GRANT` e o `COMMENT` de dono.
- **Fonte:** [CREATE DATABASE](https://www.postgresql.org/docs/current/sql-createdatabase.html); código em `dbcommands.c`.
- **Confiança:** confirmado (o item dos comentários, pelo código).

### 2.4 STRATEGY: WAL_LOG x FILE_COPY e o file_copy_method do PG18

- **WAL_LOG (padrão desde o PG15):** copia bloco a bloco e grava cada bloco no WAL. "This is the most efficient strategy in cases where the template database is small, and therefore it is the default."
- **FILE_COPY (o método antigo):** grava pouco WAL, "especially if the template database is large", mas "forces the system to perform a checkpoint both before and after the creation of the new database", o que pode pesar no sistema.
- **PG15:** "avoids the need for checkpoints during database creation. However, it might be slow if the template database is large, so the old method is still available."
- **PG18:** novo GUC `file_copy_method`, `COPY` (padrão) ou `CLONE`. `CLONE` usa `copy_file_range()` (Linux, FreeBSD) ou `copyfile` (macOS), "giving the kernel the opportunity to share disk blocks". Só vale para `STRATEGY = FILE_COPY`. Compartilhar blocos de verdade exige um sistema de arquivos com reflink (Btrfs, XFS com reflink, APFS); em ext4 não há o que compartilhar (dedução pela semântica da syscall; o relato do Anhaia na seção 8 diz o mesmo).
- **Custo medido:** o pgtestdb reporta "~500ms to prepare the template database one time, ~10ms to clone a template" (relato, benchmark do autor).
- **Consequência:** banco de dev pequeno fica no padrão WAL_LOG. FILE_COPY com `CLONE` só compensa com seed grande, PG18+ e filesystem CoW, e cobra dois checkpoints por clone.
- **Fonte:** [CREATE DATABASE](https://www.postgresql.org/docs/current/sql-createdatabase.html), [release 15](https://www.postgresql.org/docs/15/release-15.html), [release 18](https://www.postgresql.org/docs/18/release-18.html), [Resource Consumption, file_copy_method](https://www.postgresql.org/docs/current/runtime-config-resource.html), [pgtestdb](https://github.com/peterldowns/pgtestdb).
- **Confiança:** confirmado (custo em ms: relato).

### 2.5 Limite de 63 bytes no nome

- "The system uses no more than `NAMEDATALEN`-1 bytes of an identifier; longer names can be written in commands, but they will be truncated. By default, `NAMEDATALEN` is 64 so the maximum identifier length is 63 bytes."
- O truncamento é um NOTICE, não erro (`identifier "%s" will be truncated to ...`, SQLSTATE 42622), e respeita fronteira de caractere multibyte.
- **Consequência:** `tpl_` mais um SHA-256 em hex dá 68 bytes e é truncado em silêncio. Dois nomes que só diferem depois do byte 63 viram o mesmo banco. O pgtestdb usa MD5 (32 hex). O nome do clone (`wt_<worktree>`) também precisa caber, e a skill deve medir o tamanho em bytes antes de mandar o SQL.
- **Fonte:** [Lexical Structure](https://www.postgresql.org/docs/current/sql-syntax-lexical.html); `src/backend/parser/scansup.c`.
- **Confiança:** confirmado.

### 2.6 COMMENT ON DATABASE como marca de dono

- "For shared objects such as databases, roles, and tablespaces, comments are stored globally so any user connected to any database in the cluster can see all the comments for shared objects. Therefore, don't put security-critical information in comments." Lê-se com `shobj_description(oid, 'pg_database')`.
- **Consequência:** serve como marca de dono visível em todo o cluster (por exemplo, um JSON com a ferramenta, o caminho do worktree, o hash e a data). Não pôr segredo nem nada sensível ali, e lembrar que o caminho do worktree fica visível a qualquer usuário do cluster.
- **Fonte:** [COMMENT](https://www.postgresql.org/docs/current/sql-comment.html).
- **Confiança:** confirmado.

### 2.7 Advisory locks

- Escopo de sessão: "held until explicitly released or the session ends", sobrevive a rollback e é reentrante (cada lock precisa do seu unlock). Escopo de transação: liberado no fim da transação.
- `pg_try_advisory_lock` retorna `true` ou `false` sem esperar. `pg_advisory_unlock_all` roda implicitamente no fim da sessão, "even if the client disconnects ungracefully".
- **"Advisory locks are local to each database"** (coluna `database` de `pg_locks`).
- **Consequência:** todos os setups concorrentes precisam pegar o lock conectados ao mesmo banco de manutenção (por exemplo, `postgres`). Isso não atrapalha o clone, porque só sessões no banco de origem bloqueiam. A sessão que roda as migrations no template tem que desconectar antes do clone.
- **Fonte:** [Explicit Locking, Advisory Locks](https://www.postgresql.org/docs/current/explicit-locking.html#ADVISORY-LOCKS), [System Administration Functions](https://www.postgresql.org/docs/current/functions-admin.html), [pg_locks](https://www.postgresql.org/docs/current/view-pg-locks.html).
- **Confiança:** confirmado.

### 2.8 DROP DATABASE WITH (FORCE)

- Desde o PG13. Derruba sessões que o usuário pode terminar com `pg_terminate_backend`, mas não termina se houver prepared transactions, slots de replicação lógica ativos ou subscriptions; "If connections would remain, this command will fail". Só o dono executa, não pode estar conectado ao alvo e "cannot be executed inside a transaction block".
- **Fonte:** [DROP DATABASE](https://www.postgresql.org/docs/current/sql-dropdatabase.html), [release 13](https://www.postgresql.org/docs/13/release-13.html).
- **Confiança:** confirmado.

## 3. Schema por worktree e suas armadilhas

- **search_path:** o padrão é `"$user", public`; o primeiro schema é onde `CREATE TABLE` sem schema cria a tabela. Schemas não se aninham ([Schemas](https://www.postgresql.org/docs/current/ddl-schemas.html), confirmado).
- **Extensões são por banco:** "`CREATE EXTENSION` loads a new extension into the current database. There must not be an extension of the same name already loaded." Dois worktrees não podem ter versões diferentes da mesma extensão, e uma migration que roda `CREATE EXTENSION` falha ou não faz nada no segundo schema ([CREATE EXTENSION](https://www.postgresql.org/docs/current/sql-createextension.html), confirmado).
- **Tabela de controle de migrations em schema fixo:** o Drizzle grava por padrão em `{ table: "__drizzle_migrations", schema: "drizzle" }`, então todos os worktrees dividiriam o mesmo histórico se ninguém reconfigurar ([drizzle-config-file](https://orm.drizzle.team/docs/drizzle-config-file), confirmado; a consequência é dedução).
- **Prisma:** o schema vai no adapter (`{ schema: "mySchema" }`), e o shadow database do `migrate dev` é criado e apagado e exige `CREATEDB` ou superusuário ([PostgreSQL](https://www.prisma.io/docs/orm/overview/databases/postgresql), [shadow database](https://www.prisma.io/docs/orm/prisma-migrate/understanding-prisma-migrate/shadow-database), confirmado).
- **Outros pontos de quebra:** referências `public.` escritas à mão em SQL e `pg_dump` sem `-n`.

Conclusão: schema por worktree é um fallback para quando não há `CREATEDB`, e a skill deve avisar dessas quebras ao escolhê-lo.

## 4. Ferramentas e produtos de banco por branch

### 4.1 Bibliotecas de teste que já usam template por hash

**pgtestdb (peterldowns)**, confirmado pelo código (`testdb.go`, `internal/sessionlock`, `migrators/common/hash.go`):

- O hash junta usuário, senha, capacidades e o `Hash()` do migrator num MD5 encadeado. O template se chama `testdb_tpl_<md5hex>` e cada instância `testdb_tpl_<hash>_inst_<aleatório>`. O README diz que "Most migrators need to do some kind of file/directory hashing" e oferece helpers.
- Lock: um mapa em processo mais um advisory lock de sessão com id `crc32(prefixo+nome)`.
- **Marca de "pronto":** "uses the 'datistemplate' column to mark a template as having been successfully created ... If it finds a template database where 'datistemplate = false', it drops and then attempts to recreate that database." Ou seja: cria, migra, e só no fim marca `datistemplate = true`. Template meio pronto (migration que falhou no meio) é detectado e refeito.
- Limpeza: termina conexões e dropa a instância quando o teste passa; mantém quando falha, para depurar. Templates nunca são coletados.

**IntegreSQL (allaboutapps)**, confirmado pelos READMEs:

- Servidor REST que gerencia templates e um pool aquecido. O cliente calcula o hash: "Compute a hash over all related files that affect your database (migrations, fixtures, imports, etc.)". Nomes `integresql_template_<HASH>` e `integresql_test_<HASH>_<ID>`.
- Máquina de estados initialize, finalize, discard. Um segundo runner que pede o mesmo template recebe `423 Locked` e "you can just consider the template ready"; `GetTestDatabase` bloqueia até o template ser finalizado.
- Daemon é demais para N worktrees, mas a máquina de estados é um bom modelo.

**testcontainers-go, módulo Postgres**, confirmado pelo código: `Snapshot` faz `CREATE DATABASE snap WITH TEMPLATE <db>` e marca `is_template`; `Restore` dropa com `FORCE` e recria a partir do snapshot. Sem hash; um container por teste. A doc avisa para não usar o banco `postgres` como banco do container se for usar snapshots.

**Frameworks:**

- **Django:** banco de teste é `test_` + NAME; em paralelo, clones `NAME_<n>` via `CREATE DATABASE ... WITH TEMPLATE`, fechando a conexão antes ("requires closing connections to the template database", `django/db/backends/postgresql/creation.py`). Confirmado.
- **Rails:** o guia diz que os bancos são sufixados pelo número do worker (exemplo `test-database-0`), mas o código usa `"#{db_config.database}_#{i}"` (underscore). Não usa template; recria pelo schema. Guarda `schema_sha1` em `ar_internal_metadata` e só esvazia as tabelas se o hash bater: precedente direto de "hash do schema como chave de cache". Confirmado ([testing guide](https://guides.rubyonrails.org/testing.html), `activerecord/lib/active_record/test_databases.rb`, `database_tasks.rb`).
- **Laravel:** "The test databases will be suffixed with a process token", `your_db_test_1`, persistem entre runs salvo `--recreate-databases`; migra cada um ([testing](https://laravel.com/docs/12.x/testing), confirmado).
- **Consequência:** esses sufixos `_N` colidem entre worktrees se o NAME base não carregar o id do worktree. A skill tem que pôr o worktree no nome base do banco de teste, não só no de dev.

### 4.2 Produtos de branching

| Produto | O que é (doc oficial) | Serve para N worktrees numa máquina? |
| :- | :- | :- |
| Neon | "A branch is a copy-on-write clone of your data", criado de um estado atual ou passado sem carregar o pai; sequences são copiadas, então ids podem colidir. Neon Local é um proxy em Docker; com `PARENT_BRANCH_ID` cria branch ao subir e apaga ao parar | Só com conta e rede; cada proxy precisa da sua porta |
| Supabase | Branching hospedado por PR, schema das migrations e seed, sem dados de produção. CLI local: `project_id` distingue projetos no mesmo host; portas padrão 54320 a 54324. Um `experimental.stack` novo identifica stacks por diretório, branch e `--stack`, e pode mudar | Uma stack inteira por worktree, que é o fallback de container |
| Xata | Branches CoW no storage; agora open source sobre Kubernetes (CloudNativePG), e o próprio README chama de "overkill" para uma instância. pgroll é ferramenta de migration, não de branching | Pesado demais para laptop |
| PlanetScale Postgres | "Branches are completely isolated databases"; branch nova vem sem schema e sem dados, de backup vem com ambos; 100 branches de dev por padrão | Só nuvem, sem CoW, nada para dev local |
| DBLab Engine | Thin clones por CoW em ZFS ou LVM; o fornecedor fala em clonar 1 TiB em cerca de 10 s (número do fornecedor: relato). Cada clone é um Postgres na sua porta | Exige pool ZFS ou LVM; compensa só com dados grandes parecidos com produção |
| ephemeralpg (`pg_tmp`) | `initdb` e `pg_ctl` por instância temporária em porta aleatória | Teste descartável, não dados de dev persistentes |

Fontes: [Neon branching](https://neon.com/docs/introduction/branching), [Neon Local](https://neon.com/docs/local/neon-local), [Supabase branching](https://supabase.com/docs/guides/deployment/branching), [Supabase CLI config](https://supabase.com/docs/guides/local-development/cli/config), [Xata docs](https://xata.io/docs), [xataio/xata](https://github.com/xataio/xata), [pgroll](https://github.com/xataio/pgroll), [PlanetScale Postgres branching](https://planetscale.com/docs/postgres/branching), [DBLab Engine](https://github.com/postgres-ai/database-lab-engine), [ephemeralpg](https://eradman.com/ephemeralpg/). Confiança: confirmado, salvo o número de tempo do DBLab.

### 4.3 Comparação para dev local

| Abordagem | Isolamento | Custo de criar | Um servidor só | Offline |
| :- | :- | :- | :- | :- |
| Clone de TEMPLATE | Banco inteiro | ms a segundos; uma migration por hash | Sim, uma porta | Sim |
| Schema por worktree | Fraco (extensões, schemas fixos, `public.`) | Migration completa por worktree | Sim | Sim |
| Container por worktree | Cluster inteiro | Segundos mais migrations | Não, porta por worktree | Sim |
| Neon e Neon Local | Total, CoW | Quase instantâneo | Nuvem | Não |
| Xata OSS, DBLab | Total, CoW no storage | Segundos mesmo em TB | Instâncias separadas | Sim |

A ordem que planejamos (template, depois schema, depois container) bate com o que as fontes sustentam.

## 5. Gerenciadores de worktree e seus hooks

### 5.1 Tabela

| Ferramenta | Config | Setup | Teardown | Teardown roda quando | Caminhos passados ao script | Copia ignorados | Portas |
| :- | :- | :- | :- | :- | :- | :- | :- |
| Conductor | Configurações do app; `conductor.json` só é importado uma vez | Setup script | Archive script | Antes de arquivar; se falhar, "archive may not complete" | `CONDUCTOR_WORKSPACE_PATH`, `CONDUCTOR_ROOT_PATH`, `CONDUCTOR_WORKSPACE_NAME`, `CONDUCTOR_PORT`, `CONDUCTOR_DEFAULT_BRANCH`, `CONDUCTOR_IS_LOCAL` | `.worktreeinclude`, senão `.env*` | Sim, 10 por workspace |
| Orca | `orca.yaml` na raiz | `scripts.setup` | `scripts.archive` | Antes de arquivar ou remover com hooks ligados; a CLI exige `--run-hooks` | `ORCA_ROOT_PATH`, `ORCA_WORKTREE_PATH`, `ORCA_WORKSPACE_NAME`, `ORCA_WORKSPACE_ID` e aliases `CONDUCTOR_*` (sem `CONDUCTOR_PORT`) | `.worktreeinclude` só com caminhos literais; `worktree.sharedDirectories` por symlink | Não |
| Claude Code | `settings.json` | `WorktreeCreate`, que substitui a criação | `WorktreeRemove` | Só para worktrees que o próprio hook criou; nunca para subagents | JSON no stdin (`name`, `cwd`, `session_id`; remove recebe `worktree_path`) | `.worktreeinclude`, mas não quando há `WorktreeCreate` | Não |
| Cursor | `.cursor/worktrees.json` | `setup-worktree`, `-unix`, `-windows` | Nenhum | Nunca; limpeza automática com teto de 25 | `ROOT_WORKTREE_PATH` (só em exemplos) | Só com `cp` no setup | Não |
| Codex app | Configurações, salvas em `.codex/` | Setup script por plataforma | Nenhum documentado | Nunca; mantém os 15 mais recentes e apaga ao arquivar o chat | Não documentado | `.worktreeinclude` | Não |
| gtr | `git config gtr.*` ou `.gtrconfig` | `postCreate` | `preRemove`, `postRemove` | Em `git gtr rm`; `preRemove` que falha aborta, salvo `--force` | `REPO_ROOT`, `WORKTREE_PATH`, `BRANCH` | `gtr.copy.include` somado ao `.worktreeinclude` | Não |
| worktrunk (`wt`) | `.config/wt.toml` | `pre-start` (bloqueia), `post-start` (fundo) | `pre-remove` (bloqueia), `post-remove` (fundo) | Em `wt remove` e `wt merge` | Variáveis de template (`{{ branch }}`, `{{ worktree_path }}`, ...) | `wt step copy-ignored` | `hash_port`: 10000 a 19999 |
| wtp | `.wtp.yml` | `hooks.post_create` | Nenhum | Nunca | `GIT_WTP_WORKTREE_PATH`, `GIT_WTP_REPO_ROOT` | Hook `type: copy` | Não |
| rabi (ex-phantom) | `.rabi.toml` | `setup` | `pre-remove` | Em `rabi remove` e `rabi gc --apply` | `RABI_WORKSPACE`, `RABI_WORKSPACE_PATH`, `RABI_REPO_PATH`, `RABI_WORKSPACE_ID` | `.worktreeinclude` | Não |
| gwq | `.gwq.toml` | `setup_commands` | Nenhum encontrado | Nunca | Template Go (`{{.Branch}}`, `{{.Path}}`) | `copy_files` | Não |
| git | `core.hooksPath` | `post-checkout` (dispara em `worktree add`) | Nenhum | Nunca | argv: ref nula, novo HEAD, `1` | Não | Não |

vibe-kanban (em encerramento) tem setup e "cleanup script" que roda "when a workspace closes"; container-use (Dagger) está arquivado. Não pesquisei branchlet, ccmanager, crystal, sculptor e uzi.

Confiança: confirmado pela doc ou pelo código de cada ferramenta, exceto onde marcado abaixo.

### 5.2 Detalhes que importam

- **Conductor não lê mais arquivo do repo.** "After the import, Conductor doesn't read or change these files, so editing them has no effect." A doc manda versionar a lógica como script e deixar a configuração do app como uma linha: "make each Conductor setting a one-line call: `./script/conductor-setup.sh`." É o único que distribui portas: "Conductor allocates ten ports to each workspace: `CONDUCTOR_PORT` through `CONDUCTOR_PORT+9`", não definido em workspace na nuvem. O modo "Nonconcurrent" é a saída que ele mesmo sugere para projetos com uma porta fixa ou um banco local só. ([scripts](https://www.conductor.build/docs/reference/scripts), [settings](https://www.conductor.build/docs/reference/settings), [environment variables](https://www.conductor.build/docs/reference/environment-variables), [files to copy](https://www.conductor.build/docs/reference/files-to-copy))
- **Orca:** o setup roda num runner Bash com `set -e`, e `setupAgentStartupPolicy: wait-for-setup` segura o agente até o setup terminar bem. O setup vem do `orca.yaml` do worktree novo; o archive, do checkout principal. Archive que falha bloqueia a remoção, e `--force` não dispensa isso. `.worktreeinclude`: "Glob patterns containing `*` or `?` and negation starting with `!` are skipped." ([orca-yaml.mdx](https://github.com/stablyai/orca/blob/main/docs/site/content/docs/model/orca-yaml.mdx))
- **Claude Code:** `WorktreeCreate` substitui o `git worktree add` padrão inteiro e precisa imprimir o caminho como última linha não vazia do stdout (o resto vai para stderr); se falhar ou não imprimir, a criação falha. Dispara para `--worktree`, `EnterWorktree`, subagents com `isolation: "worktree"` e sessões em background; não dispara para `git worktree add` via Bash. "When a subagent or a workflow agent finishes, Claude Code keeps the worktree your WorktreeCreate hook made for it and doesn't run your WorktreeRemove hook." No caminho padrão (sem hook), não existe hook "depois de criar": o setup tem que ser chamado pelo agente, pelo usuário, ou embrulhado num `WorktreeCreate` completo. Usar `SessionStart` lendo o `cwd` é dedução minha (relato). A doc também avisa que arquivos ignorados como `.env` "don't count, so you can lose them at exit", e que runs com `-p` não limpam o worktree. ([hooks](https://code.claude.com/docs/en/hooks), [worktrees](https://code.claude.com/docs/en/worktrees))
- **Cursor:** `cursor.com/docs/configuration/worktrees` hoje redireciona para uma página com a marca "Grok Build". Sem chave de teardown. Limpeza a cada 6 h com teto de 25 worktrees somando todos os workspaces, e "Cleanup does not read git status, so a worktree holding uncommitted changes... is removed like any other". Worktrees feitos com `git worktree add` também entram na limpeza. ([worktrees](https://docs.grok.com/build/agents-window/configuration/worktrees))
- **Codex app:** "Setup scripts run automatically when Codex creates a new worktree at the start of a new chat." Sem teardown documentado. "By default, Codex keeps your most recent 15 Codex-managed worktrees", e apaga ao arquivar o chat, salvando um snapshot antes. Os nomes `CODEX_SOURCE_TREE_PATH` e `CODEX_WORKTREE_PATH` só aparecem numa página de terceiros (relato). ([local environments](https://developers.openai.com/codex/app/local-environments), [worktrees](https://developers.openai.com/codex/app/worktrees))
- **worktrunk `hash_port`:** `10000 + (DefaultHasher(branch) % 10000)`, sem checar colisão nem porta em uso. O `DefaultHasher` do Rust pode mudar entre versões, então não dá para reproduzir fora do `wt`. Tem também `sanitize_db` (`[a-z0-9_]`, até 48 caracteres mais sufixo de hash de 3) e uma receita de Postgres por worktree em Docker na doc de tips. ([hook.md](https://github.com/max-sixty/worktrunk/blob/main/docs/src/content/docs/hook.md), [tips-patterns.md](https://github.com/max-sixty/worktrunk/blob/main/docs/src/content/docs/tips-patterns.md), `src/config/expansion.rs`)
- **rabi:** "Write setup hooks to tolerate repeated execution." Mesmo princípio que a skill precisa: setup idempotente. ([yoiailabs/rabi](https://github.com/yoiailabs/rabi))

### 5.3 O que o git oferece

- `post-checkout` roda depois de `git worktree add` (salvo `--no-checkout`) com a ref nula como primeiro parâmetro; como também roda em toda troca de branch, a criação se reconhece pelo `$1` só de zeros.
- Não há hook para `git worktree remove`, nem para `prune`. `remove` só apaga worktree limpo, a menos que `--force`.
- `git worktree lock --reason` impede prune, move e delete.
- `extensions.worktreeConfig` mais `git config --worktree` guarda valores por worktree (porta, nome do banco) num arquivo que qualquer ferramenta lê; Git antigo recusa repositórios com essa extensão.
- **Fonte:** [githooks](https://git-scm.com/docs/githooks), [git-worktree](https://git-scm.com/docs/git-worktree), [git-config](https://git-scm.com/docs/git-config).
- **Confiança:** confirmado.

### 5.4 Convergências

- **`.worktreeinclude` virou formato comum** (convenção): Claude Code, Conductor, Codex, gtr, rabi e worktrunk leem; o Orca lê só caminhos literais.
- **Ninguém concorda no nome das variáveis** (convenção, pela tabela). Scripts que recebem os caminhos como argumento e caem para `git rev-parse --show-toplevel` e `--git-common-dir` funcionam em todos.
- **Teardown é o elo fraco** (convenção): Cursor, Codex, wtp, gwq e o git não têm; Claude Code e Orca têm com exceções.

## 6. Portas, hostnames e cookies

### 6.1 portless

- **O que é:** "Portless gives local dev servers stable, named `.localhost` URLs. It assigns each server an available port and runs a local reverse proxy that routes requests by hostname." Repositório `vercel-labs/portless`, Node 24+.
- **Proxy:** desde a 0.9.0 usa HTTPS na 443 (antes HTTP na 1355), com sudo automático no macOS e Linux, `--no-tls` para HTTP na 80 ou `-p 1355` para a porta antiga sem privilégio. A primeira execução HTTPS instala uma CA local.
- **Portas do app:** define `PORT` e em geral `HOST` antes de rodar o comando; apps recebem porta livre entre 4000 e 4999; `PORTLESS_URL` traz a URL. Para frameworks que ignoram `PORT`, injeta `--port`, ou registra-se uma porta fixa com `portless alias`.
- **Worktrees:** "In git worktrees, the branch name is prepended as a subdomain prefix (e.g. `fix-ui.myapp.localhost`)", só em worktrees ligados, não no checkout principal. Modo `directory` usa o nome da pasta, estável entre trocas de branch. Labels truncados em 63 caracteres (limite de DNS). Hostnames duplicados falham antes do app subir.
- **Docker Compose:** cada serviço com porta HTTP ganha `https://<service>.<project>.localhost`.
- **Safari:** depende do resolvedor do sistema; `portless hosts sync` mexe no `/etc/hosts` (ligado por padrão).
- **Fonte:** [README](https://github.com/vercel-labs/portless), [CHANGELOG](https://github.com/vercel-labs/portless/blob/main/CHANGELOG.md), [configuration](https://portless.sh/configuration), [commands](https://portless.sh/commands).
- **Confiança:** confirmado.
- **Relato de uso:** o PR [buildinternet/uploads#271](https://github.com/buildinternet/uploads/pull/271) adotou o portless porque o cookie de sessão emitido em `127.0.0.1:8788` não valia em `:4321` nem em `:8787`, e `localhost` e `127.0.0.1` eram sites de cookie diferentes. Em task runner sem TTY o proxy tem que subir antes ("no TTY means no sudo prompt"), e um `~/.portless/ca.srl` com dono root gerou certificados de 0 byte sem que `portless doctor` notasse.

### 6.2 Alternativas

- **Caddy:** serve hostnames locais em HTTPS com CA própria, confiada localmente "if permitted"; instalar a raiz pode falhar em container ou como serviço sem privilégio ([automatic HTTPS](https://caddyserver.com/docs/automatic-https), confirmado).
- **Traefik com labels Docker:** `defaultRule` é ``Host(`{{ normalize .Name }}`)``, `exposedByDefault` é true, e com várias portas expostas usa a menor ([Docker provider](https://doc.traefik.io/traefik/reference/install-configuration/providers/docker/), confirmado).
- **localias:** usa Caddy, atualiza `/etc/hosts`, roda em macOS, Linux e WSL2, exemplos com `.test` ([peterldowns/localias](https://github.com/peterldowns/localias), confirmado).
- **puma-dev** (último push 2024), **hotel** (último push 2023-10, não arquivado mas parado) e **chalet** (fork do hotel, parado): não servem como base nova.

### 6.3 `.localhost` e quem resolve

- RFC 6761 §6.3: "Name resolution APIs and libraries SHOULD recognize localhost names as special and SHOULD always return the IP loopback address". É SHOULD, não MUST, por isso o comportamento varia entre resolvedores do sistema ([RFC 6761](https://www.rfc-editor.org/rfc/rfc6761.txt), confirmado).
- curl resolve `*.localhost` para loopback desde a 7.85.0 (agosto de 2022) ([changes](https://curl.se/changes.html), confirmado).
- Chrome e Firefox resolvem `*.localhost` sozinhos (relato parcial, [bug 1220810 da Mozilla](https://bugzilla.mozilla.org/show_bug.cgi?id=1220810)); Safari depende do SO, como diz a doc do portless. Ferramentas dentro de container ou que usam o glibc podem precisar de entrada no `/etc/hosts`.

### 6.4 Cookies não isolam por porta

- RFC 6265 §8.5: "Cookies do not provide isolation by port. If a cookie is readable by a service running on one port, the cookie is also readable by a service running on another port of the same server." ([RFC 6265](https://www.rfc-editor.org/rfc/rfc6265.txt), confirmado.)
- `localhost:3001` e `localhost:3002` dividem cookies; cookies host-only em `a.app.localhost` e `b.app.localhost` não. Um cookie com `Domain=.app.localhost` volta a cruzar todos os worktrees.
- localStorage é por origem (esquema, host e porta), então isola por porta; a página do MDN fala do protocolo e remete à same-origin policy ([localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage)).
- **Relato:** [anthropics/claude-code#53604](https://github.com/anthropics/claude-code/issues/53604): previews do Claude Code Desktop em portas diferentes dividiam o mesmo cookie jar; logar no app B deslogava o app A.
- **Consequência:** porta por worktree resolve colisão de bind, mas não isola sessão de login. Para isolar sessão, é preciso hostname por worktree (portless, Caddy) ou nome de cookie por worktree.

### 6.5 Estratégias de alocação de porta

- **Faixa efêmera do Linux:** "The default values are 32768 and 60999" para `ip_local_port_range`; `ip_local_reserved_ports` tira portas da atribuição automática ([ip-sysctl](https://github.com/torvalds/linux/blob/master/Documentation/networking/ip-sysctl.rst), confirmado). Blocos de porta devem ficar abaixo de 32768.
- **get-port:** admite corrida entre pegar a porta e usá-la ("a very tiny chance of a race condition") e reserva em processo por 15 a 30 s ([get-port](https://github.com/sindresorhus/get-port), confirmado).
- **Hash puro colide:** o worktree-pg avisa que "Ports picked by hashing the branch name collide sooner than you think" e combina faixa configurada, sondagem (pula portas reservadas, privilegiadas, na faixa efêmera, presas a qualquer container Docker mesmo parado, ou em uso) e um registro com "sticky ports" sob file lock e escrita atômica ([worktree-pg](https://github.com/LysCongThanh/worktree-pg), relato, v0.1). Pela conta do aniversário, com blocos de 10 numa faixa de 10000 portas (1000 blocos), a chance de colisão entre 10 worktrees já passa de 4%, e entre 30 passa de 35% (cálculo meu).
- **Open Food Facts:** slots numerados de 1 a 19 com base por serviço (8081 frontend, 8181 Mongo, 8281 Postgres, 8381 Redis, 8481 Keycloak), reivindicação atômica e slot pulado se as portas estiverem presas ([how to run several worktrees](https://openfoodfacts.github.io/openfoodfacts-server/dev/how-to-run-several-worktrees/), doc do projeto, relato).

## 7. Docker Compose e Redis

### 7.1 Compose

- **Nome do projeto:** "By default, Compose assigns the project name based on the name of the directory that contains the Compose file." Precedência: `-p`, `COMPOSE_PROJECT_NAME`, `name:` no arquivo, diretório. Só minúsculas, dígitos, `-` e `_`, começando por letra ou dígito ([project name](https://docs.docker.com/compose/how-tos/project-name/), confirmado). Dois worktrees em pastas com o mesmo nome final (`../a/app` e `../b/app`) colidem (dedução).
- **`container_name`:** "Compose does not scale a service beyond one container if the Compose file specifies a `container_name`. Attempting to do so results in an error." ([services](https://docs.docker.com/reference/compose-file/services/), confirmado). Como nomes de container são globais no daemon, um `container_name` fixo também impede um segundo projeto (dedução).
- **Rede e volumes:** rede `<project>_default`; volumes nomeados viram `<project>_<volume>`, mas com `name:` explícito o volume "is used as is and is not scoped with the stack name" e volta a ser compartilhado ([networking](https://docs.docker.com/compose/how-tos/networking/), [volumes](https://docs.docker.com/reference/compose-file/volumes/), confirmado).
- **Portas publicadas** não têm escopo de projeto: dois projetos com `5432:5432` brigam (comportamento padrão do Docker; a doc não diz explicitamente).
- **Teardown:** `down` remove containers e redes; `-v` remove volumes nomeados e anônimos; `--remove-orphans` remove containers de serviços que saíram do arquivo ([compose down](https://docs.docker.com/reference/cli/docker/compose/down/), confirmado).

### 7.2 Redis

- `databases 16` no `redis.conf`, ids de 0 a 15 ([redis.conf](https://github.com/redis/redis/blob/unstable/redis.conf), confirmado).
- SELECT: "New connections always use database zero"; todos os bancos vão para o mesmo RDB ou AOF; "Don't use them to run multiple unrelated applications in a single Redis instance"; "When using Redis Cluster, the `SELECT` command cannot be used, since Redis Cluster only supports database zero"; em Redis Software e Redis Cloud o SELECT não faz nada ([SELECT](https://redis.io/docs/latest/commands/select/), confirmado).
- **Consequência:** índice 0 para o checkout principal, 1 a 15 para worktrees (teto de 15); o cliente tem que refazer o SELECT ao reconectar; com Cluster ou Redis gerenciado, cair para prefixo de chave.
- **Relato:** no Open Food Facts, streams do Redis compartilhado levaram eventos de deleção do Keycloak para outro worktree, com dano "irreversible, in somebody else's data". Isolar só o banco relacional não basta.

## 8. O que os praticantes relatam

Todos relato, salvo onde indicado.

1. **incident.io** ([How we're shipping faster with Claude Code and Git Worktrees](https://incident.io/blog/shipping-faster-with-claude-code-and-git-worktrees), 2025-06): 4 a 5 agentes; "juggling databases, ports, and local services"; o alvo era ambiente efêmero com banco próprio, ainda não construído.
2. **Upsun** ([Git worktrees for parallel AI coding agents](https://developer.upsun.com/posts/ai/git-worktrees-for-parallel-ai-coding-agents)): "Worktrees share the same local database, Docker daemon, and cache directories"; portas padrão iguais; `.env` e `node_modules` ausentes; cita worktrees automáticos ocupando 9,82 GB em 20 minutos num código de cerca de 2 GB e 15 worktrees esquecidos.
3. **Open Food Facts** ([How to run several worktrees](https://openfoodfacts.github.io/openfoodfacts-server/dev/how-to-run-several-worktrees/)): sufixo por worktree em `COMPOSE_PROJECT_NAME`, tags de imagem, volumes, redes e hostname `w<n>.openfoodfacts.localhost`; sem isso, o `down` de um worktree "destroys the other's data"; "browser cookies are scoped by hostname, not port"; recursos ficam no disco até um `make prune`; atribuição em Makefile vence variável herdada, então overrides vão no `.envrc`.
4. **Gabriel Anhaia** ([Five Agents, One Dev Database](https://dev.to/gabrielanhaia/five-agents-one-dev-database-clone-a-postgres-per-worktree-with-postgres-18-je7)): migration de um worktree renomeia coluna e o agente de outro passa a "consertar" código que não estava quebrado; no PG18 precisa de `file_copy_method = clone` e `STRATEGY = FILE_COPY`, e em ext4 não há reflink; truncamento em 63 bytes só com NOTICE, e `feat/auth-v2` e `feat/auth_v2` colidem depois de sanitizar; dropar o banco antes de remover o worktree; o clone é um snapshot e precisa ser refeito quando chegam migrations; o banco de teste também precisa de clone.
5. **worktree-pg** ([README](https://github.com/LysCongThanh/worktree-pg), v0.1, 2026-10): é o desenho mais próximo do nosso. Fingerprint do template cobre entradas, comandos, extensões e versão major do Postgres; build sob advisory lock ("16 agents starting at once still trigger exactly one migrate run"); publicação por rename atômico; bancos e roles com marca em `COMMENT`; `gc` para worktrees apagados com `rm -rf`; integra com `WorktreeCreate`/`WorktreeRemove`. Container por worktree custa "a 20-second start".
6. **Augusto Chirico** ([Claude Code loves worktrees. Your infrastructure doesn't.](https://dev.to/augusto_chirico/claude-code-loves-worktrees-your-infrastructure-doesnt-kfi)): colisão de porta; schema inesperado; Compose por worktree transforma o laptop num data center; `.env` ausente.
7. **Rohan Sharma** ([Every AI agent tool creates git worktrees...](https://dev.to/rohansx/every-ai-agent-tool-creates-git-worktrees-none-of-them-make-worktrees-actually-work-3ae9)): namespace do Compose compartilhado; 5 worktrees com 2 GB de `node_modules` cada; teardown manual (`rm`, `prune`, `docker down`).
8. **Fórum do Cursor** ([Cursor-agent does not inherit from direnv](https://forum.cursor.com/t/cursor-agent-does-not-inherit-from-direnv/154356), 2026-03): a CLI abre um `zsh -c` não interativo que não lê `.zshrc`, então o direnv não carrega; a equipe chamou de "known issue" sem previsão. Um texto em japonês diz o mesmo do Bash do Claude Code (não aberto).
9. **pnpm** ([pnpm + Git Worktrees for Multi-Agent Development](https://pnpm.io/git-worktrees), doc oficial, confirmado): cada worktree precisa do seu `node_modules`; com `virtualStoreType: global` os installs seguintes "are nearly instant"; não dividir um store gravável entre agentes que não confiam um no outro.
10. **koenvg** ([When worktrees share RAM](https://dev.to/koenvg/when-worktrees-share-ram-gba)): `tsc`, Vitest e ESLint em paralelo levam a máquina ao swap; a solução foi um lock de máquina para comandos pesados.
11. **inotify:** relatos no fórum do Cursor de o próprio editor esgotar o limite de cerca de 65 mil watches e travar o Vite com ENOSPC ([fórum](https://forum.cursor.com/t/linux-extensionhost-filewatcher-exhaust-inotify-limit-65k-blocks-vite-dev-tools-enospc/162635)); cada watch custa cerca de 1 KB de memória do kernel ([Coder](https://coder.com/docs/guides/troubleshooting/inotify-watch-limits)).
12. **Simon Willison** ([Embracing the parallel coding agent lifestyle](https://simonwillison.net/2025/Oct/5/parallel-coding-agents/), 2025-10): ainda não usava worktrees, e sim checkouts novos em `/tmp`; nada sobre banco ou porta.

**Falhas que se repetem** (convenção): portas padrão iguais; cookies compartilhados entre portas; `.env` ausente e shell não interativo sem direnv; migrations divergentes entre branches num banco compartilhado e clones que ficam velhos; nome de projeto do Compose colidindo; teardown de um worktree apagando dados de outro; recursos órfãos (containers, bancos, worktrees); disco e tempo de install; RAM e inotify.

## 9. O que sugere um desenho diferente e lacunas

**Desenhos alternativos com respaldo:**

- **Registro em vez de hash puro para portas** (worktree-pg, Open Food Facts, get-port): hash dá um ponto de partida estável, mas a porta final tem que passar por sondagem e ficar gravada. O Conductor já entrega um bloco de 10; quando `CONDUCTOR_PORT` existe, ele deve vencer.
- **Slots numerados em vez de hash** (Open Food Facts): um índice pequeno (1 a N) serve ao mesmo tempo para bloco de porta, índice do Redis e sufixo de nome, e o teto de 15 do Redis já limita N. É mais simples de raciocinar do que três hashes independentes.
- **Hostname por worktree em vez de porta** (portless, Open Food Facts): resolve cookies, coisa que porta não resolve.
- **Recriar o clone quando o hash muda, não só criar** (Anhaia, Rails `schema_sha1`): o `check` precisa comparar o hash atual das migrations com o do template de onde o clone saiu e avisar que o banco do worktree está velho.
- **Máquina de estados do template** (IntegreSQL, pgtestdb): criar, migrar, e só então marcar `datistemplate`; template existente sem a marca é lixo de uma tentativa que falhou e deve ser refeito.
- **Container por worktree como padrão** (worktrunk, Supabase CLI): isola tudo, mas custa segundos por worktree e um bloco de portas; fica bem como fallback, como já planejamos.

**Lacunas que não estavam na lista:**

- Comentário, `ALTER DATABASE ... SET` e `GRANT` não vão no clone (seção 2.3).
- Template não pode ser dropado sem `IS_TEMPLATE false` antes (2.2), e `DROP ... WITH (FORCE)` não roda dentro de transação (2.8).
- Sanitização de nome: `feat/auth-v2` e `feat/auth_v2` colidem; a saída é sufixo de hash curto, como o `sanitize_db` do worktrunk.
- Redis Cluster e Redis gerenciado ignoram SELECT; streams e pub/sub vazam entre worktrees.
- `name:` explícito em volume do Compose desfaz o escopo por projeto.
- `.env` e `.worktreeinclude`: o `WorktreeCreate` do Claude Code desliga o `.worktreeinclude`, e o Orca ignora globs nele.
- Shells de agente não carregam direnv; o setup deve gravar valores num arquivo que o app lê (`.env.local` ou parecido), não só exportar variáveis.
- Metadados por worktree podem morar em `git config --worktree` (5.3) em vez de num arquivo novo.
- Recursos que não são banco: `node_modules` (pnpm global virtual store), RAM, inotify, filas e buckets locais (MinIO, por exemplo).
- Cookie com `Domain=` amplo e previews embutidos (como o do Claude Code Desktop) furam o isolamento por hostname.

## 10. O que isso muda na skill

1. **Nome do template:** `tpl_<hash curto>` com 16 a 32 caracteres hex (não SHA-256 inteiro), e conferir em bytes que todo nome gerado cabe em 63; o hash deve incluir também a versão major do Postgres e a lista de extensões, como faz o worktree-pg.
2. **Lock:** `pg_advisory_lock` com chave derivada do nome do template, sempre conectado ao banco `postgres`; dentro do lock, conferir de novo se o template já existe.
3. **Marca de pronto:** criar o template como banco comum, migrar e semear, desconectar, e só então `IS_TEMPLATE true` e `ALLOW_CONNECTIONS false`. Template sem `datistemplate` é resto de falha: dropar e refazer.
4. **Clone:** `CREATE DATABASE wt_<x> TEMPLATE tpl_<h>` em WAL_LOG; em 55006, listar as sessões no template e mandar o usuário fechá-las (ou terminá-las com permissão). Depois do clone, reaplicar `ALTER DATABASE ... SET`, `GRANT` e o `COMMENT` de dono, porque nada disso é copiado. Mencionar `file_copy_method = clone` só como opção para seed grande em PG18+ com filesystem CoW.
5. **Marca de dono:** `COMMENT ON DATABASE` com JSON (ferramenta, worktree, hash de origem, data), lembrando que é visível em todo o cluster; o `prune` só toca bancos com essa marca.
6. **Teardown não é garantido:** tratar `teardown` como atalho e `check`/`prune` como o mecanismo real, reconciliando bancos, índices de Redis, projetos Compose e portas com `git worktree list --porcelain`. Antes de dropar template, `IS_TEMPLATE false`; drop com `WITH (FORCE)` fora de transação.
7. **Banco velho:** o `check` compara o hash atual com o hash gravado no clone e avisa quando há migrations novas; oferecer recriar.
8. **Portas:** quando `CONDUCTOR_PORT` existir, usar o bloco dele. Senão, hash como ponto de partida, mas com sondagem e registro (file lock e escrita atômica), faixa abaixo de 32768, e a porta escolhida gravada. Considerar um índice de slot único que sirva para porta, Redis e nomes.
9. **Cookies:** deixar claro que porta não isola login; recomendar hostname por worktree (portless ou proxy equivalente) quando o app usa cookie de sessão, e avisar sobre `Domain=` amplo.
10. **Redis:** índice 1 a 15 (0 fica com o checkout principal), com teto de 15 worktrees; prefixo de chave quando o alvo é Cluster ou gerenciado; avisar que streams e pub/sub também precisam de isolamento.
11. **Compose:** `COMPOSE_PROJECT_NAME` explícito por worktree (nunca o basename da pasta), detectar e avisar sobre `container_name` fixo, `name:` em volume e portas publicadas fixas; teardown com `down -v --remove-orphans`.
12. **Banco de teste:** sufixo do worktree no nome base, antes do sufixo `_N` dos frameworks (Django, Rails, Laravel), para não colidir entre worktrees.
13. **Integração com as ferramentas:** scripts que recebem caminho do worktree e do checkout principal por argumento, com fallback para `git rev-parse`; adaptadores finos para Conductor (linha nas configurações), `orca.yaml`, `.cursor/worktrees.json`, Codex, `.config/wt.toml`, `.gtrconfig`, `.wtp.yml`, `.rabi.toml`, `post-checkout` opcional; e, no Claude Code, saber que `WorktreeCreate` substitui a criação e desliga o `.worktreeinclude`.
14. **`.worktreeinclude`:** escrever só caminhos literais, para o Orca aceitar.
15. **Setup idempotente** (rabi, Orca com `set -e`): rodar de novo não pode duplicar nem quebrar nada.
16. **Ambiente:** gravar os valores num arquivo que o app lê, porque shells de agente não carregam direnv.
17. **Prior art para citar e comparar:** worktree-pg é quase o mesmo desenho; vale rodá-lo como baseline antes de escrever a skill (regra do repo sobre referência).

## 11. Fontes

Oficiais e código-fonte (consultadas em 2026-12-03):

- PostgreSQL, CREATE DATABASE: https://www.postgresql.org/docs/current/sql-createdatabase.html
- PostgreSQL, ALTER DATABASE: https://www.postgresql.org/docs/current/sql-alterdatabase.html
- PostgreSQL, Template Databases: https://www.postgresql.org/docs/current/manage-ag-templatedbs.html
- PostgreSQL, DROP DATABASE: https://www.postgresql.org/docs/current/sql-dropdatabase.html
- PostgreSQL, COMMENT: https://www.postgresql.org/docs/current/sql-comment.html
- PostgreSQL, Lexical Structure: https://www.postgresql.org/docs/current/sql-syntax-lexical.html
- PostgreSQL, Explicit Locking: https://www.postgresql.org/docs/current/explicit-locking.html
- PostgreSQL, System Administration Functions: https://www.postgresql.org/docs/current/functions-admin.html
- PostgreSQL, pg_locks: https://www.postgresql.org/docs/current/view-pg-locks.html
- PostgreSQL, Resource Consumption (`file_copy_method`): https://www.postgresql.org/docs/current/runtime-config-resource.html
- PostgreSQL, Schemas: https://www.postgresql.org/docs/current/ddl-schemas.html
- PostgreSQL, CREATE EXTENSION: https://www.postgresql.org/docs/current/sql-createextension.html
- PostgreSQL, release notes 13, 15, 18 e 19: https://www.postgresql.org/docs/13/release-13.html, https://www.postgresql.org/docs/15/release-15.html, https://www.postgresql.org/docs/18/release-18.html, https://www.postgresql.org/docs/19/release-19.html
- PostgreSQL, código-fonte: https://github.com/postgres/postgres (`dbcommands.c`, `procarray.c`, `scansup.c`)
- pgtestdb: https://github.com/peterldowns/pgtestdb
- IntegreSQL: https://github.com/allaboutapps/integresql
- testcontainers-go, módulo Postgres: https://github.com/testcontainers/testcontainers-go/tree/main/modules/postgres
- Django, testing: https://docs.djangoproject.com/en/stable/topics/testing/overview/
- Rails, testing guide: https://guides.rubyonrails.org/testing.html
- Laravel, testing: https://laravel.com/docs/12.x/testing
- Drizzle, config file: https://orm.drizzle.team/docs/drizzle-config-file
- Prisma, PostgreSQL: https://www.prisma.io/docs/orm/overview/databases/postgresql
- Prisma, shadow database: https://www.prisma.io/docs/orm/prisma-migrate/understanding-prisma-migrate/shadow-database
- Neon, branching: https://neon.com/docs/introduction/branching
- Neon Local: https://neon.com/docs/local/neon-local
- Supabase, branching: https://supabase.com/docs/guides/deployment/branching
- Supabase CLI, config: https://supabase.com/docs/guides/local-development/cli/config
- Xata: https://xata.io/docs e https://github.com/xataio/xata
- pgroll: https://github.com/xataio/pgroll
- PlanetScale, Postgres branching: https://planetscale.com/docs/postgres/branching
- DBLab Engine: https://github.com/postgres-ai/database-lab-engine
- ephemeralpg: https://eradman.com/ephemeralpg/
- Conductor, scripts: https://www.conductor.build/docs/reference/scripts
- Conductor, settings: https://www.conductor.build/docs/reference/settings
- Conductor, environment variables: https://www.conductor.build/docs/reference/environment-variables
- Conductor, files to copy: https://www.conductor.build/docs/reference/files-to-copy
- Orca, `orca.yaml`: https://github.com/stablyai/orca/blob/main/docs/site/content/docs/model/orca-yaml.mdx
- Claude Code, hooks: https://code.claude.com/docs/en/hooks
- Claude Code, worktrees: https://code.claude.com/docs/en/worktrees
- Cursor (Grok Build), worktrees: https://docs.grok.com/build/agents-window/configuration/worktrees
- Codex app, local environments: https://developers.openai.com/codex/app/local-environments
- Codex app, worktrees: https://developers.openai.com/codex/app/worktrees
- git-worktree-runner: https://github.com/coderabbitai/git-worktree-runner/blob/main/docs/configuration.md
- worktrunk, hooks: https://github.com/max-sixty/worktrunk/blob/main/docs/src/content/docs/hook.md
- worktrunk, tips and patterns: https://github.com/max-sixty/worktrunk/blob/main/docs/src/content/docs/tips-patterns.md
- wtp: https://github.com/satococoa/wtp
- rabi (ex-phantom): https://github.com/yoiailabs/rabi
- gwq: https://github.com/d-kuro/gwq
- vibe-kanban: https://github.com/BloopAI/vibe-kanban
- container-use: https://github.com/dagger/container-use
- Git, githooks: https://git-scm.com/docs/githooks
- Git, git-worktree: https://git-scm.com/docs/git-worktree
- Git, git-config: https://git-scm.com/docs/git-config
- portless: https://github.com/vercel-labs/portless, https://portless.sh/configuration, https://portless.sh/commands
- Caddy, automatic HTTPS: https://caddyserver.com/docs/automatic-https
- Traefik, Docker provider: https://doc.traefik.io/traefik/reference/install-configuration/providers/docker/
- localias: https://github.com/peterldowns/localias
- RFC 6761: https://www.rfc-editor.org/rfc/rfc6761.txt
- RFC 6265: https://www.rfc-editor.org/rfc/rfc6265.txt
- curl, changes: https://curl.se/changes.html
- MDN, localStorage: https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage
- Docker Compose, project name: https://docs.docker.com/compose/how-tos/project-name/
- Docker Compose, services: https://docs.docker.com/reference/compose-file/services/
- Docker Compose, networking: https://docs.docker.com/compose/how-tos/networking/
- Docker Compose, volumes: https://docs.docker.com/reference/compose-file/volumes/
- Docker Compose, down: https://docs.docker.com/reference/cli/docker/compose/down/
- Linux, ip-sysctl: https://github.com/torvalds/linux/blob/master/Documentation/networking/ip-sysctl.rst
- get-port: https://github.com/sindresorhus/get-port
- Redis, redis.conf: https://github.com/redis/redis/blob/unstable/redis.conf
- Redis, SELECT: https://redis.io/docs/latest/commands/select/
- pnpm, git worktrees: https://pnpm.io/git-worktrees

Comunidade (anedótico):

- worktree-pg: https://github.com/LysCongThanh/worktree-pg
- Open Food Facts, several worktrees: https://openfoodfacts.github.io/openfoodfacts-server/dev/how-to-run-several-worktrees/
- buildinternet/uploads#271: https://github.com/buildinternet/uploads/pull/271
- anthropics/claude-code#53604: https://github.com/anthropics/claude-code/issues/53604
- incident.io: https://incident.io/blog/shipping-faster-with-claude-code-and-git-worktrees
- Upsun: https://developer.upsun.com/posts/ai/git-worktrees-for-parallel-ai-coding-agents
- Gabriel Anhaia: https://dev.to/gabrielanhaia/five-agents-one-dev-database-clone-a-postgres-per-worktree-with-postgres-18-je7
- Augusto Chirico: https://dev.to/augusto_chirico/claude-code-loves-worktrees-your-infrastructure-doesnt-kfi
- Rohan Sharma: https://dev.to/rohansx/every-ai-agent-tool-creates-git-worktrees-none-of-them-make-worktrees-actually-work-3ae9
- koenvg: https://dev.to/koenvg/when-worktrees-share-ram-gba
- Simon Willison: https://simonwillison.net/2025/Oct/5/parallel-coding-agents/
- Fórum do Cursor, direnv: https://forum.cursor.com/t/cursor-agent-does-not-inherit-from-direnv/154356
- Fórum do Cursor, inotify: https://forum.cursor.com/t/linux-extensionhost-filewatcher-exhaust-inotify-limit-65k-blocks-vite-dev-tools-enospc/162635
- Coder, inotify watch limits: https://coder.com/docs/guides/troubleshooting/inotify-watch-limits
- Mozilla, bug 1220810: https://bugzilla.mozilla.org/show_bug.cgi?id=1220810

Não verificado: a página npm do worktree-compose (403), `@databases/pg-test`, a convenção `TEST_ENV_NUMBER` do gem parallel_tests, os nomes de variáveis do Codex e a versão exata em que o Firefox passou a resolver `*.localhost`.

Notas relacionadas neste repositório:

- [guardrails-e-modo-afk.md](guardrails-e-modo-afk.md)
- [fabrica-de-software.md](fabrica-de-software.md)
- [harness-de-agentes.md](harness-de-agentes.md)
