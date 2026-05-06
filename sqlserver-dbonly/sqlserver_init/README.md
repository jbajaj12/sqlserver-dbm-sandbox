# SQL Server Initialization

This folder contains the startup files used by the `ssql` container in the SQL Server DBM sandbox.

## Files

### `entrypoint.sh`

`entrypoint.sh` replaces the default SQL Server container entrypoint.

It does three things:

1. Starts SQL Server in the background with `/opt/mssql/bin/sqlservr`.
2. Waits 20 seconds for SQL Server to accept connections.
3. Runs `/init.sql` with `sqlcmd`.

After the init script runs, it calls `wait` so the SQL Server process keeps the container alive.

This file is mounted by `docker-compose.yaml`:

```yaml
volumes:
  - ./sqlserver_init/entrypoint.sh:/entrypoint.sh
entrypoint: /bin/bash /entrypoint.sh
```

### `init.sql`

`init.sql` bootstraps the database used by the sandbox.

It creates the DBM monitoring login:

```sql
CREATE LOGIN datadog WITH PASSWORD = 'Password2!';
CREATE USER datadog FOR LOGIN datadog;
GRANT CONNECT ANY DATABASE to datadog;
GRANT VIEW SERVER STATE to datadog;
GRANT VIEW ANY DEFINITION to datadog;
```

These grants let the Datadog Agent connect and collect DBM metadata, activity samples, query metrics, query samples, and schema information.

It also creates the demo database objects:

- `MyDatabase`
- `Employees`
- Stored procedure `GetTopEmployee`
- Query-generator tables: `users`, `orders`, `products`, `categories`
- Seed rows for the query-generator tables

`GetTopEmployee` is used by the custom query in `conf.d/sqlserver.d/conf.yaml`.

## When This Runs

The init flow runs when the SQL Server container starts:

```text
docker compose up
  -> ssql container starts
  -> entrypoint.sh starts SQL Server
  -> entrypoint.sh runs init.sql
  -> Datadog Agent and query-generator connect after SQL Server is ready
```

## Important Notes

- `init.sql` is designed for a fresh local sandbox. Some statements, like `CREATE TABLE`, are not idempotent and will fail if re-run against an already initialized database.
- If you change `init.sql`, recreate the SQL Server container so the init script runs again.
- The query generator now waits for the database connection and tables before generating workload, but SQL Server initialization still needs time to complete.
- Plain-text passwords are acceptable for this local sandbox only. Production setups should use secret management.

## Useful Commands

Connect to SQL Server as `sa`:

```bash
docker exec -it sqlserver /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P 'Password1!' -C -N
```

Check that `MyDatabase` exists:

```sql
SELECT name FROM sys.databases WHERE name = 'MyDatabase';
GO
```

Check the `datadog` login permissions:

```sql
SELECT perm.permission_name, perm.state_desc
FROM sys.server_permissions perm
JOIN sys.server_principals prin
  ON perm.grantee_principal_id = prin.principal_id
WHERE prin.name = 'datadog';
GO
```

