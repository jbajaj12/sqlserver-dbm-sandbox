# SQL Server DBM Sandbox Peer Walkthrough

Use this guide to explain the `sqlserver-dbonly` sandbox to peers. The goal is not to demo every file, but to show how a local SQL Server, Datadog Agent, DBM config, and synthetic workload fit together.

---

## 1. Start With The Purpose

**Talk track:**

> "This folder is a local Docker sandbox for Datadog Database Monitoring on SQL Server. It gives us a repeatable environment where SQL Server runs locally, the Datadog Agent monitors it, and a query generator creates database traffic so DBM has real query activity to collect."

What it proves:

- SQL Server DBM can be enabled with a dedicated low-privilege `datadog` login.
- The Datadog Agent can collect query metrics, query samples, activity, metadata, and custom query output.
- Synthetic traffic makes the DBM UI populate without needing a real application.

The main folder is:

```text
sqlserver-dbonly/
```

---

## 2. Explain The Architecture

There are four containers in `docker-compose.yaml`:

```text
Datadog Agent  --->  SQL Server
                     ^
                     |
              Query Generator

Docker Usage container reports sandbox usage separately.
```

**Walkthrough:**

1. `ssql` runs Microsoft SQL Server 2022.
2. `ddagent` runs the Datadog Agent and connects to SQL Server over ODBC.
3. `query-generator` runs a Python script that continuously sends `SELECT`, `INSERT`, and `UPDATE` queries.
4. `docker-usage` is unrelated to DBM behavior; it reports sandbox usage internally.

**Talk track:**

> "The important relationship is Agent to SQL Server for monitoring, and query generator to SQL Server for workload. The Agent is read-only from a database perspective, while the query generator uses `sa` because it writes data."

---

## 3. Show The Compose File

Open:

```text
docker-compose.yaml
```

Point out the Datadog Agent service:

```yaml
ddagent:
  image: datadog/agent:7.61.0
  container_name: datadog-sqlserver
  env_file:
    - ~/sandbox.docker.env
```

Key points:

- `~/sandbox.docker.env` provides `DD_API_KEY`.
- `DD_APM_ENABLED`, `DD_LOGS_ENABLED`, and container log collection are enabled for the sandbox.
- The Agent mounts the SQL Server integration config from `conf.d/sqlserver.d/conf.yaml`.
- The Agent also mounts ODBC files from `datadog_init/`.

Then point out SQL Server:

```yaml
ssql:
  image: mcr.microsoft.com/mssql/server:2022-latest
  platform: linux/amd64
  container_name: sqlserver
```

Key points:

- SQL Server does not have a native ARM image, so `platform: linux/amd64` matters on Apple Silicon.
- The SQL Server container mounts `init.sql` and `entrypoint.sh`.
- The entrypoint starts SQL Server, waits, then initializes the database.

Finally point out the query generator:

```yaml
query-generator:
  build:
    context: ./query-generator
  container_name: query-generator
  depends_on:
    - ssql
```

Key points:

- This is the workload source.
- It depends on SQL Server being up.
- It is configured by `query-generator/config.yaml`.

---

## 4. Walk Through Startup Order

When someone runs:

```bash
docker compose build
docker compose up
```

The flow is:

1. Docker builds the query generator image.
2. SQL Server starts.
3. `sqlserver_init/entrypoint.sh` waits about 20 seconds.
4. The entrypoint runs `sqlserver_init/init.sql`.
5. `init.sql` creates the monitoring user, database, tables, seed data, and stored procedure.
6. The Datadog Agent starts the SQL Server integration.
7. The query generator waits for the required tables.
8. The query generator starts sending batches of random SQL queries.
9. DBM data appears in Datadog after a few minutes.

**Talk track:**

> "The most important thing to remember is that the database initializes itself on container startup. We do not manually create tables after the fact. The Agent and query generator are both expecting the objects from `init.sql` to exist."

---

## 5. Explain The SQL Initialization

Open:

```text
sqlserver_init/init.sql
```

This file does two jobs.

First, it creates the Datadog monitoring login:

```sql
CREATE LOGIN datadog WITH PASSWORD = 'Password2!';
CREATE USER datadog FOR LOGIN datadog;
GRANT CONNECT ANY DATABASE to datadog;
GRANT VIEW SERVER STATE to datadog;
GRANT VIEW ANY DEFINITION to datadog;
```

Explain the permissions:

- `VIEW SERVER STATE`: lets DBM collect query/activity/wait metadata.
- `VIEW ANY DEFINITION`: lets DBM collect schema and object metadata.
- `CONNECT ANY DATABASE`: lets the Agent connect across databases on SQL Server 2014+.

Second, it creates demo data:

- `MyDatabase`
- `Employees`
- Stored procedure `GetTopEmployee`
- Query generator tables: `users`, `orders`, `products`, `categories`
- Seed rows for each table

**Talk track:**

> "This is the production pattern we want customers to follow conceptually: create a dedicated `datadog` login with monitoring permissions. The password is plain text here only because this is a local sandbox."

---

## 6. Explain The Agent DBM Config

Open:

```text
conf.d/sqlserver.d/conf.yaml
```

The most important line is:

```yaml
dbm: true
```

That turns on Database Monitoring. Without it, the SQL Server integration can still collect basic SQL Server metrics, but DBM query metrics and samples will not be enabled.

Key fields:

```yaml
host: 'ssql,1433'
reported_hostname: docker-ssql.local
database: MyDatabase
username: datadog
password: Password2!
connector: odbc
driver: '{ODBC Driver 18 for SQL Server}'
connection_string: "TrustServerCertificate=yes;Encrypt=yes"
```

Explain them:

- `host: 'ssql,1433'`: uses Docker service discovery to reach SQL Server.
- `reported_hostname`: controls how the database appears in Datadog.
- `database`: points the check at `MyDatabase`.
- `username/password`: use the dedicated `datadog` monitoring user.
- `connector: odbc`: this is a Linux Agent container, so it uses ODBC.
- `driver`: tells the Agent which SQL Server ODBC driver to use.
- `TrustServerCertificate=yes`: acceptable for this sandbox because SQL Server is local and using a self-signed certificate pattern.

Also show the custom query:

```yaml
custom_queries:
  - query: EXEC GetTopEmployee
```

**Talk track:**

> "This custom query is here to show that the Agent can run SQL and turn results into Datadog metrics and tags. The stored procedure returns one employee, and the config maps `EmployeeID` as a count while using the name fields as tags."

---

## 7. Explain ODBC

Open:

```text
datadog_init/odbc.ini
datadog_init/odbcinst.ini
```

These register the Microsoft ODBC Driver inside the Agent container.

**Talk track:**

> "Because this Agent is running on Linux, it needs Microsoft ODBC Driver 18 for SQL Server. In production Windows environments, customers commonly use ADO/OLE DB instead. This sandbox uses ODBC because it is Docker/Linux."

Important distinction:

- Linux Agent: `connector: odbc` plus Microsoft ODBC Driver.
- Windows Agent: usually `connector: adodbapi` plus Microsoft OLE DB provider.

---

## 8. Explain The Query Generator

Open:

```text
query-generator/config.yaml
query-generator/query_generator.py
```

`config.yaml` defines:

- Which databases are enabled.
- Which tables are used.
- Which query types are generated.
- How many queries run per batch.

Current important settings:

```yaml
num_queries: 100
query_types:
  - SELECT
  - INSERT
  - UPDATE
```

`query_generator.py` does this:

1. Loads `config.yaml`.
2. Connects to SQL Server using `sa`.
3. Checks that all expected tables exist.
4. Randomly generates SQL statements.
5. Executes 100 queries per batch.
6. Sleeps 5 seconds.
7. Repeats until the container stops.

**Talk track:**

> "The query generator is intentionally noisy. It gives DBM query metrics and samples to ingest, so when we open the Datadog UI we are not waiting for organic traffic."

---

## 9. Run The Sandbox

From this folder:

```bash
cd dbm/docker/sqlserver-dbonly
docker compose build
docker compose up
```

Or run in the background:

```bash
docker compose up -d
```

Prerequisite:

```bash
cat ~/sandbox.docker.env
```

It should contain:

```bash
DD_API_KEY=<YOUR_API_KEY>
# DD_SITE=datadoghq.eu
```

Use `DD_SITE` only for non-US1 sites.

---

## 10. Validate Locally

Check SQL Server:

```bash
docker exec -it sqlserver /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P 'Password1!' -C -N
```

Useful SQL checks:

```sql
SELECT name FROM sys.databases;
GO

USE MyDatabase;
GO

SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES;
GO

EXEC GetTopEmployee;
GO
```

Check the Datadog Agent:

```bash
docker exec -it datadog-sqlserver agent status
```

Look for the `sqlserver` check and confirm it is `[OK]`.

Check the query generator:

```bash
docker logs -f query-generator
```

Look for messages showing successful query execution.

---

## 11. Validate In Datadog

After a few minutes, check:

- Database Monitoring page: SQL Server should appear as `docker-ssql.local`.
- Query Metrics: random `SELECT`, `INSERT`, and `UPDATE` statements should appear.
- Query Samples: individual query executions should appear.
- Metrics Explorer: SQL Server metrics should appear under `sqlserver.*`.
- Custom query output: data from `EXEC GetTopEmployee` should appear as configured metrics/tags.

**Talk track:**

> "Local validation tells us the containers and Agent check are healthy. Datadog validation tells us DBM telemetry is actually making it to the product."

---

## 12. Explain Sandbox Versus Production

Be clear about what is sandbox-only:

- Passwords are plain text here; production should use secrets management.
- SQL Server runs in Docker here; production SQL Server is usually on Windows or managed infrastructure.
- `TrustServerCertificate=yes` is acceptable for local testing, but production TLS should be reviewed.
- `DD_LOG_LEVEL=debug` is useful for troubleshooting, but production should normally use default log level.
- The query generator is fake workload, not an app pattern.

What carries over to production:

- Create a dedicated `datadog` monitoring user.
- Grant the required DBM permissions.
- Enable `dbm: true`.
- Use the correct connector and driver for the Agent host.
- Restart the Agent and validate with `agent status`.

---

## 13. Close With The Mental Model

Use this as the final summary:

> "This sandbox has three core moving parts: SQL Server as the monitored database, Datadog Agent as the collector, and the query generator as synthetic workload. `init.sql` prepares the database and permissions, `conf.yaml` enables DBM, and `query_generator.py` creates activity for DBM to observe."

If peers remember only one config line, make it:

```yaml
dbm: true
```

If they remember only one SQL concept, make it:

```sql
GRANT VIEW SERVER STATE to datadog;
GRANT VIEW ANY DEFINITION to datadog;
GRANT CONNECT ANY DATABASE to datadog;
```

If they remember only one validation command, make it:

```bash
docker exec -it datadog-sqlserver agent status
```

