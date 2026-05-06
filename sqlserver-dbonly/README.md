# SQL Server DBM Sandbox

A local Docker Compose environment for testing [Datadog Database Monitoring (DBM)](https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/) with SQL Server.

---

## What This Project Does

This sandbox spins up 4 Docker containers that simulate a real-world database monitoring setup:

1. **SQL Server** (`ssql`) — A SQL Server 2022 instance with tables, seed data, and a stored procedure
2. **Datadog Agent** (`ddagent`) — Monitors the database, collecting query metrics, execution plans, and activity
3. **Query Generator** (`query-generator`) — A Python app that creates continuous synthetic database traffic (SELECT, INSERT, UPDATE)
4. **Docker Usage** (`docker-usage`) — Reports sandbox usage to an internal Datadog endpoint

## Architecture

```
┌──────────────────────┐       monitors        ┌──────────────────────┐
│    Datadog Agent      │ ──────────────────►   │     SQL Server       │
│  (datadog-sqlserver)  │   ODBC on port 1433   │     (ssql)           │
│  Agent v7.61.0        │                       │     2022-latest      │
└──────────────────────┘                        └──────────────────────┘
                                                         ▲
                                                         │ queries via ODBC
                                                ┌──────────────────────┐
                                                │   Query Generator    │
                                                │   (Python + Faker)   │
                                                └──────────────────────┘

┌──────────────────────┐
│    Docker Usage       │  (reports sandbox usage to Pluto)
│    (nginx)            │
└──────────────────────┘
```

## Project Structure

```
sqlserver-dbonly/
├── conf.d/
│   └── sqlserver.d/
│       └── conf.yaml            # Datadog SQL Server integration config (DBM, custom queries)
├── datadog_init/
│   ├── odbc.ini                 # ODBC data source config
│   └── odbcinst.ini             # ODBC driver registration
├── docker-compose.yaml          # Orchestrates all 4 services
├── docker-usage/
│   └── docker-usage.sh          # Usage tracking script
├── query-generator/
│   ├── config.yaml              # Database targets, tables, query settings
│   ├── Dockerfile               # Python 3.8 + ODBC Driver 18
│   ├── query_generator.py       # Main Python app — generates random queries
│   ├── README.md                # Query generator docs
│   └── requirements.txt         # Python deps (pyodbc, faker, pyyaml)
├── README.md                    # This file
└── sqlserver_init/
    ├── entrypoint.sh            # Starts SQL Server, waits, runs init.sql
    └── init.sql                 # Creates DB, tables, users, seed data, stored procedure
```

Optional examples live separately in the sibling `sqlserver-dbonly-examples/` folder.

## File-by-File Breakdown

### `docker-compose.yaml`

Defines all 4 services:

- **`ddagent`** — Runs the Datadog Agent with APM, logs, and the SQL Server integration enabled. Reads your API key from `~/sandbox.docker.env`. Mounts the integration config and ODBC files.
- **`ssql`** — Runs SQL Server 2022. Uses `platform: linux/amd64` (required for Apple Silicon Macs since SQL Server has no ARM image). Mounts `init.sql` and a custom `entrypoint.sh`.
- **`query-generator`** — Builds and runs the Python query generator. Depends on `ssql`.
- **`docker-usage`** — An nginx container that runs a usage tracking script.

Examples for a second SQL Server instance (`ssql-2`) live in the sibling `sqlserver-dbonly-examples/optional-second-sqlserver/` folder.

### `sqlserver_init/entrypoint.sh`

Starts SQL Server in the background, waits 20 seconds for it to initialize, then runs `init.sql` using `sqlcmd`.

### `sqlserver_init/init.sql`

Executes in order:

1. Creates the `datadog` login/user with DBM permissions (`VIEW SERVER STATE`, `VIEW ANY DEFINITION`, `CONNECT ANY DATABASE`)
2. Creates `MyDatabase` if it doesn't exist
3. Creates an `Employees` table with 3 sample rows
4. Creates a stored procedure `GetTopEmployee` and grants execute to the `datadog` user
5. Creates 4 tables for the query generator: `users`, `orders`, `products`, `categories` — each with seed data

### `conf.d/sqlserver.d/conf.yaml`

The Datadog Agent SQL Server integration configuration:

- `dbm: true` — enables Database Monitoring (query metrics, plans, activity)
- Connects to SQL Server using the `datadog` user (not `sa`) with limited read/monitoring permissions
- Uses ODBC Driver 18 with `TrustServerCertificate=yes`
- Includes a **custom query** that runs `EXEC GetTopEmployee` and exposes results as Datadog metrics/tags

### `query-generator/query_generator.py`

A Python app that:

1. Reads `config.yaml` for database targets and table definitions
2. Connects to SQL Server via ODBC using the `sa` user
3. Waits until all 4 tables exist (retries up to 30 times)
4. Generates **100 random queries per batch** (SELECT, INSERT, UPDATE) using the Faker library for realistic random data
5. Sleeps 5 seconds between batches
6. Handles SIGTERM/SIGINT for graceful shutdown

### `query-generator/config.yaml`

Defines:

- **Database targets**: `sqlserver` (ssql) and `sqlserver-2` (ssql-2, but second instance is not running by default)
- **Query generation settings**: 100 queries per batch, query types (SELECT/INSERT/UPDATE), table and column definitions

## Key Concepts

| Concept | What It Means Here |
|---|---|
| **DBM (Database Monitoring)** | Datadog feature that collects query metrics, execution plans, and wait events from databases |
| **ODBC** | The protocol the Datadog Agent uses to talk to SQL Server (configured via `odbc.ini` and `odbcinst.ini`) |
| **`datadog` user vs `sa`** | The Agent uses a limited `datadog` user (read-only + monitoring permissions). The query generator uses `sa` (superadmin) because it needs to write data. |
| **Custom Queries** | The Agent can run arbitrary SQL and expose results as metrics/tags — here it runs `EXEC GetTopEmployee` |
| **`platform: linux/amd64`** | SQL Server has no ARM image, so this forces x86 emulation on Apple Silicon Macs (slower but functional) |

---

## Getting Started

### Prerequisites

- **Docker** installed and running — verify with `docker --version`. Install from [here](https://docs.docker.com/get-docker/) if needed.
- **A Datadog API key**

### Step 1: Configure your API key

Create a file at `~/sandbox.docker.env`:

```bash
DD_API_KEY=<YOUR_API_KEY>
# DD_SITE=datadoghq.eu  (only if using a non-US1 site)
```

> This should have been done as part of the [sandbox configuration process](https://datadoghq.atlassian.net/wiki/spaces/TS/pages/795345286/Sandboxes#Configure-local-variables).

### Step 2: Build the images

```bash
docker compose build
```

This builds the query-generator image (installs Python, ODBC driver, pip dependencies). The other services use pre-built images.

### Step 3: Start everything

```bash
docker compose up
```

Add `-d` to run in the background. The startup sequence is:

1. SQL Server starts (~20 seconds to initialize)
2. `entrypoint.sh` runs `init.sql` (creates DB, tables, users, seed data)
3. Datadog Agent starts and connects to SQL Server via ODBC
4. Query generator waits 10 seconds, checks tables exist, then starts generating queries

---

## Testing and Verification

### Verify SQL Server is healthy

Connect to the SQL Server container:

```bash
docker exec -it sqlserver /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P 'Password1!' -C -N
```

Then run some queries:

```sql
-- Check the database exists
SELECT name FROM sys.databases;
GO

-- Switch to MyDatabase
USE MyDatabase;
GO

-- Check tables were created
SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES;
GO

-- Check seed data
SELECT * FROM Employees;
GO
SELECT * FROM users;
GO

-- Run the stored procedure
EXEC GetTopEmployee;
GO

-- Check the datadog user exists
SELECT name FROM sys.server_principals WHERE name = 'datadog';
GO
```

### Verify the Datadog Agent is running

```bash
# Check full Agent status
docker exec -it datadog-sqlserver agent status

# Check SQL Server integration specifically
docker exec -it datadog-sqlserver agent status | grep -A 20 "sqlserver"
```

Look for:
- The SQL Server check should show as running with no errors
- DBM should be enabled
- The custom query (`EXEC GetTopEmployee`) should be listed

### Verify the query generator is working

```bash
docker logs -f query-generator
```

You should see output like:

```
Successfully connected to sqlserver (database: MyDatabase)
All tables are ready
Starting continuous query generation...
Successfully executed query on sqlserver: SELECT name, email FROM users WHERE ...
Successfully executed query on sqlserver: INSERT INTO orders (name, price) VALUES ...
Completed batch of 100 queries. Waiting before next batch...
```

### Check Datadog UI

After a few minutes, go to your Datadog instance:

1. **Database Monitoring** page (`/databases`) — you should see `docker-ssql.local` listed
2. **Query Metrics** — shows the SELECT/INSERT/UPDATE queries from the generator with execution stats
3. **Query Samples** — shows individual query executions with plans
4. **Metrics Explorer** — search for `sqlserver.*` to see database metrics
5. **Custom Metrics** — the `GetTopEmployee` stored procedure results should appear

---

## Common Operations

### Update the Datadog Agent image

```bash
docker compose pull ddagent
```

### Restart the Agent (after config changes)

```bash
docker restart datadog-sqlserver
```

### Recreate the Agent (after docker-compose.yaml changes)

```bash
docker compose up -d --force-recreate ddagent
```

### Generate a flare

```bash
docker exec -it datadog-sqlserver agent flare --local -e test@test.com
```

Answer the prompt with `N` to generate it locally. Then copy it out:

```bash
docker cp datadog-sqlserver:/tmp/<FLARE_FILENAME>.zip ~/Downloads/
```

### Stop everything

```bash
docker compose down
```

---

## Things to Experiment With

- **Change query batch size**: Edit `query-generator/config.yaml` — change `num_queries: 100` to generate more or fewer queries per batch
- **Add DELETE queries**: Add `DELETE` to `query_types` in `config.yaml` (also requires adding a `generate_delete_query` method in `query_generator.py`)
- **Enable the second SQL Server**: Use `../sqlserver-dbonly-examples/optional-second-sqlserver/docker-compose.ssql-2.yaml` and copy the matching instance block from `../sqlserver-dbonly-examples/optional-second-sqlserver/conf.yaml`
- **Change the Agent version**: Edit the image tag on line 3 of `docker-compose.yaml` (e.g., `datadog/agent:latest`)
- **Modify the integration config**: Edit `conf.d/sqlserver.d/conf.yaml`, then restart the agent with `docker restart datadog-sqlserver`

---

## Docker Tips — Clean Up Local Resources

```bash
# Remove exited containers
docker rm $(docker ps -f status=exited -aq)

# Remove dangling images
docker rmi $(docker images -f "dangling=true" -q)

# Remove dangling volumes
docker volume rm $(docker volume ls -qf dangling=true)
```
