# SQL Server DBM Examples

These files are examples only. They live outside the active `sqlserver-dbonly` sandbox so the runnable local setup stays focused.

## Minimal Database Setup

`minimal-database-setup/init.sql` creates only:

- `MyDatabase`
- `Employees`
- Seed employee rows
- `GetTopEmployee`

Use it when you want a tiny SQL Server database for custom-query testing without the full DBM/query-generator table setup.

## Optional Second SQL Server

`optional-second-sqlserver/docker-compose.ssql-2.yaml` shows how to add a second SQL Server container.

Example usage from the `sqlserver-dbonly` folder:

```bash
docker compose -f docker-compose.yaml -f ../sqlserver-dbonly-examples/optional-second-sqlserver/docker-compose.ssql-2.yaml up
```

`optional-second-sqlserver/conf.yaml` is the matching Datadog SQL Server integration instance for that second local container. Copy its instance block into `sqlserver-dbonly/conf.d/sqlserver.d/conf.yaml` if you want the Agent to monitor `ssql-2`.

## Azure SQL Example

`azure-sql/conf.yaml` is a placeholder example for monitoring an Azure SQL database. Replace the placeholder username and password before using it.
