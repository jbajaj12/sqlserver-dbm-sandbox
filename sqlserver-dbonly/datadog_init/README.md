# Datadog Agent ODBC Setup

This folder contains the ODBC configuration mounted into the Datadog Agent
container for the SQL Server DBM sandbox.

The Agent SQL Server integration connects with ODBC:

```yaml
connector: odbc
driver: '{ODBC Driver 18 for SQL Server}'
```

The files here tell unixODBC inside the Agent container where to find that
Microsoft SQL Server driver.

## Files

### `odbcinst.ini`

Registers the ODBC driver name used by `conf.d/sqlserver.d/conf.yaml`:

```ini
[ODBC Driver 18 for SQL Server]
Description=Microsoft ODBC Driver 18 for SQL Server
Driver=/opt/microsoft/msodbcsql18/lib64/libmsodbcsql-18.4.so.1.1
UsageCount=1
```

If the driver name in `conf.yaml` changes, this registered name must change to
match.

### `odbc.ini`

Defines a simple DSN named `datadog` that points to the same SQL Server ODBC
driver:

```ini
[datadog]
Driver=/opt/microsoft/msodbcsql18/lib64/libmsodbcsql-18.4.so.1.1
```

This sandbox primarily uses the driver name from `conf.yaml`, but keeping the
DSN available is useful for ODBC tooling and troubleshooting inside the Agent
container.

## How These Files Are Used

`docker-compose.yaml` mounts both files into the Datadog Agent's embedded ODBC
configuration directory:

```yaml
./datadog_init/odbc.ini:/opt/datadog-agent/embedded/etc/odbc.ini
./datadog_init/odbcinst.ini:/opt/datadog-agent/embedded/etc/odbcinst.ini
```

Without these files, the Agent may fail to connect with an ODBC driver discovery
error, even if SQL Server is running and the credentials are correct.

## When To Change This

Only update these files if:

- The Datadog Agent image changes the installed SQL Server ODBC driver path.
- You switch from ODBC Driver 18 to a different SQL Server ODBC driver.
- You need to troubleshoot ODBC driver discovery from inside the Agent
  container.
