# DBM Guide

This guide uses the local SQL Server sandbox to walk through the smallest working path for Datadog Database Monitoring (DBM).

- Where DBM is enabled in the Agent config.
- Which SQL Server permissions DBM needs.
- How the sandbox creates enough query traffic for DBM data to populate.
- How to confirm DBM is working from `agent status` and the Datadog UI.

The short version:

```text
DBM needs three things:
1. A Datadog Agent that can reach SQL Server.
2. A read-only monitoring login with DBM permissions.
3. dbm: true in the SQL Server integration config.
```

---

## 1. Before You Start

From this folder:

```bash
cd dbm/docker/sqlserver-dbonly
```

Make sure Docker is running and the Datadog API key file exists:

```bash
test -f ~/sandbox.docker.env && echo "API key file exists"
```

The file should contain:

```bash
DD_API_KEY=<YOUR_API_KEY>
# DD_SITE=datadoghq.eu
```

Use `DD_SITE` only if the account is not US1.

SQL Server schema collection requires SQL Server 2017 or higher. This sandbox uses SQL Server 2022, so it satisfies that requirement.

---

## 2. Connecting the Pieces

The sandbox has a simple flow:

```text
Query Generator ---> SQL Server <--- Datadog Agent ---> Datadog DBM
```

In `docker-compose.yaml`:

- `ssql` runs SQL Server 2022.
- `ddagent` runs the Datadog Agent.
- `query-generator` creates continuous `SELECT`, `INSERT`, and `UPDATE` traffic.
- The Agent mounts `conf.d/sqlserver.d/conf.yaml` as its SQL Server integration config.

The query generator creates traffic, SQL Server runs it, and the Agent sends DBM data to Datadog.

---

## 3. Required SQL Permissions

The SQL setup lives in `sqlserver_init/init.sql`.

The important setup is:

```sql
CREATE LOGIN datadog WITH PASSWORD = 'Password2!';
CREATE USER datadog FOR LOGIN datadog;
GRANT CONNECT ANY DATABASE to datadog;
GRANT VIEW SERVER STATE to datadog;
GRANT VIEW ANY DEFINITION to datadog;
```

The permissions map to what DBM collects:

- `VIEW SERVER STATE`: lets DBM collect query activity, wait stats, and execution metadata.
- `VIEW ANY DEFINITION`: lets DBM collect schema and object metadata.
- `CONNECT ANY DATABASE`: lets the Agent connect across databases on SQL Server 2014+.

Verify permissions on the SQL Server instance. The `datadog` user needs these server-level permissions for DBM, and they may already be granted:

```sql
SELECT perm.permission_name, perm.state_desc
FROM sys.server_permissions perm
JOIN sys.server_principals prin ON perm.grantee_principal_id = prin.principal_id
WHERE prin.name = 'datadog';
GO
```

Grant anything missing:

```sql
GRANT VIEW SERVER STATE to datadog;
GO
GRANT VIEW ANY DEFINITION to datadog;
GO
GRANT CONNECT ANY DATABASE to datadog;
GO
```

The `datadog` user is a monitoring login, not an application user. It reads SQL Server performance and metadata views so DBM can build query metrics, samples, and schema context.

---

## 4. Config Line That Enables DBM

The Agent config lives in `conf.d/sqlserver.d/conf.yaml`.

The most important line is:

```yaml
dbm: true
```

In this sandbox, the minimal working DBM config is:

```yaml
init_config:

instances:
  - dbm: true
    host: 'ssql,1433'
    reported_hostname: docker-ssql.local
    database: MyDatabase
    username: datadog
    password: Password2!
    connector: odbc
    driver: '{ODBC Driver 18 for SQL Server}'
    connection_string: "TrustServerCertificate=yes;Encrypt=yes"
    database_autodiscovery: true
    collect_schemas:
      enabled: true
```

The important parts:

- `dbm: true` turns on Database Monitoring.
- `host: 'ssql,1433'` points the Agent at SQL Server in Docker.
- `username/password` use the dedicated `datadog` login.
- `connector: odbc` and `driver` are used because this Agent runs in Linux/Docker.
- `reported_hostname` controls the database name in Datadog: `docker-ssql.local`.

For an existing SQL Server integration, `dbm: true` is the required config change. The rest is connection detail the basic integration already needs.

---

## 5. Start The Sandbox

Start everything:

```bash
docker compose up -d --build
```

Give SQL Server and the Agent a few minutes to initialize.

Check the containers:

```bash
docker compose ps
```

Check that the query generator is creating workload:

```bash
docker logs --tail 50 query-generator
```

The query generator is intentionally noisy. Without query traffic, DBM may be enabled, but there will not be much data during the session.

---

## 6. Validate Locally

Check the Datadog Agent:

```bash
docker exec -it datadog-sqlserver agent status
```

In the `sqlserver` section, look for:

```text
Instance ID: sqlserver:<id> [OK]
Database Monitoring Activity Samples: Last Run: 1, Total: 169
Database Monitoring Metadata Samples: Last Run: 1, Total: 6
Database Monitoring Query Metrics: Last Run: 1, Total: 27
Database Monitoring Query Samples: Last Run: 5, Total: 43
```

What success means:

- `[OK]` means the SQL Server check is running.
- `Activity Samples` means DBM can see active database work.
- `Query Metrics` means DBM is aggregating query performance.
- `Query Samples` means DBM is capturing individual executions.
- `Metadata Samples` means DBM is sending schema/database context.

If the DBM lines are missing, check that `dbm: true` is present and restart the Agent:

```bash
docker restart datadog-sqlserver
```

---

## 7. Validate In Datadog

After 2-5 minutes, open Datadog:

- Database Monitoring: confirm SQL Server appears as `docker-ssql.local`.
- Query Metrics: look for generated `SELECT`, `INSERT`, and `UPDATE` statements.
- Query Samples: confirm individual query executions are visible.
- Metrics Explorer: confirm standard `sqlserver.*` metrics are still present.

The basic SQL Server integration gives SQL Server metrics. DBM adds query-level visibility: which queries ran, how often, how long they took, and what execution samples looked like.

---

## 8. Customer Translation

For a customer who already has the SQL Server integration working, the minimal change is:

```diff
instances:
-  - host: 'sql-prod-01.example.com,1433'
+  - dbm: true
+    host: 'sql-prod-01.example.com,1433'
     username: datadog
     password: 'ENC[datadog_user_database_password]'
     connector: adodbapi
     adoprovider: MSOLEDBSQL
```

And these SQL grants must exist:

```sql
GRANT VIEW SERVER STATE to datadog;
GRANT VIEW ANY DEFINITION to datadog;
GRANT CONNECT ANY DATABASE to datadog;
```

Then restart the Agent:

```powershell
Restart-Service -Name datadogagent
```

Validate with:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
```

If the standard SQL Server integration is already working, enabling DBM usually does not require new networking, a new Agent, or a driver change. Add any missing DBM permissions, add `dbm: true`, restart, and validate.

---

## 9. Fast Troubleshooting


| Symptom                        | Likely Cause                               | Fix                                               |
| ------------------------------ | ------------------------------------------ | ------------------------------------------------- |
| `sqlserver` check is `[ERROR]` | Connection, auth, or driver issue          | Check host, port, credentials, ODBC/OLE DB driver |
| Permission error               | Missing SQL grants                         | Re-run the three DBM `GRANT` statements           |
| No DBM lines in `agent status` | `dbm: true` missing or Agent not restarted | Add `dbm: true`, restart Agent                    |
| DBM lines have zero counts     | Agent just started or no workload          | Wait a few minutes, check `query-generator` logs  |
| Database missing in UI         | Data not flushed yet or wrong site/API key | Wait 2-5 minutes, check `~/sandbox.docker.env`    |


---

## 10. Close

Three things to remember:

```text
Permissions: VIEW SERVER STATE, VIEW ANY DEFINITION, CONNECT ANY DATABASE
Config: dbm: true
Validation: agent status includes Database Monitoring sample lines
```

Cleanup when finished:

```bash
docker compose down
```

