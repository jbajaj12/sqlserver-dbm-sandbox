# Datadog Database Monitoring for SQL Server — Customer Enablement Guide

This document walks through how to set up Datadog Database Monitoring (DBM) for a self-hosted SQL Server, using this sandbox project as a working reference. Each section maps the [official Datadog documentation](https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/) to the corresponding sandbox file so you can see and demonstrate exactly how each step works in practice.

---

## Table of Contents

1. [Overview: What is DBM?](#1-overview-what-is-dbm)
2. [Prerequisites](#2-prerequisites)
3. [Step 1: Grant the Agent Access (Database Side)](#3-step-1-grant-the-agent-access-database-side)
4. [Step 2: Install and Configure the Datadog Agent](#4-step-2-install-and-configure-the-datadog-agent)
5. [Step 3a: Configure the ODBC Driver (Linux)](#5-step-3a-configure-the-odbc-driver-linux)
6. [Step 3b: Configure the ADO Driver (Windows)](#6-step-3b-configure-the-ado-driver-windows)
7. [Step 4: Validate the Setup](#7-step-4-validate-the-setup)
8. [Optional: Custom Queries](#8-optional-custom-queries)
9. [Optional: Reported Hostname for Proxied Connections](#9-optional-reported-hostname-for-proxied-connections)
10. [Optional: Advanced Configurations](#10-optional-advanced-configurations)
11. [Sandbox vs. Production: Key Differences](#11-sandbox-vs-production-key-differences)
12. [Quick Reference: Docs-to-Sandbox Mapping](#12-quick-reference-docs-to-sandbox-mapping)
13. [Troubleshooting Checklist](#13-troubleshooting-checklist)

---

## 1. Overview: What is DBM?

Datadog Database Monitoring provides deep visibility into SQL Server databases by collecting:

| What DBM Collects | Why It Matters |
|---|---|
| **Query Metrics** | Aggregated performance stats for every query — execution count, avg duration, rows returned, etc. |
| **Query Samples** | Individual query executions with full execution plans — find slow queries and understand *why* they're slow |
| **Activity Samples** | Real-time view of what's executing on the database — active sessions, wait events, blocking |
| **Database Metadata** | Schema info, table structures — enriches the UI with context |
| **Custom Queries** | Run arbitrary SQL and expose results as Datadog metrics/tags |

**Supported SQL Server versions:** 2012, 2014, 2016, 2017, 2019, 2022

**Required Agent version:** 7.41.0+

**Performance impact:** Less than 1% of query execution time and less than 1% CPU on the database host.

> **Reference:** [Official Setup Docs](https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/)

---

## 2. Prerequisites

Before starting, the customer needs:

- **A Datadog account** with a valid API key
- **Datadog Agent** installed (on the SQL Server host or a machine that can reach it)
- **Network access** from the Agent to SQL Server on port 1433
- **Admin access** to SQL Server to create the monitoring login

> **Important:** The Agent must connect *directly* to the SQL Server host — not through a proxy, load balancer, or connection pooler. If it connects through different hosts (e.g., failover), metrics will be inaccurate.

### How the sandbox handles this

In the sandbox, all of this is handled by Docker networking. The Agent container (`ddagent`) connects directly to the SQL Server container (`ssql`) using the Docker service name as the hostname. The API key is read from `~/sandbox.docker.env`.

---

## 3. Step 1: Grant the Agent Access (Database Side)

This is the most critical step. The customer must create a dedicated `datadog` login on their SQL Server with specific read-only permissions.

### What the official docs say

Run the following SQL on the SQL Server:

```sql
CREATE LOGIN datadog WITH PASSWORD = '<PASSWORD>';
CREATE USER datadog FOR LOGIN datadog;
GRANT CONNECT ANY DATABASE to datadog;
GRANT VIEW SERVER STATE to datadog;
GRANT VIEW ANY DEFINITION to datadog;
```

For Log Shipping or SQL Server Agent Monitoring (Agent v7.50+/v7.57+), also run:

```sql
USE msdb;
CREATE USER datadog FOR LOGIN datadog;
GRANT SELECT to datadog;
```

### How the sandbox implements this

**File:** `sqlserver_init/init.sql` (lines 1-21)

```sql
CREATE LOGIN datadog WITH PASSWORD = 'Password2!';
GO
CREATE USER datadog FOR LOGIN datadog;
GO
GRANT CONNECT ANY DATABASE to datadog;
GO
GRANT VIEW SERVER STATE to datadog;
GO
GRANT VIEW ANY DEFINITION to datadog;
GO
```

This runs automatically when the SQL Server container starts, via the entrypoint script (`sqlserver_init/entrypoint.sh`).

### What each permission does

| Permission | Purpose |
|---|---|
| `CREATE LOGIN` / `CREATE USER` | Creates a dedicated monitoring account separate from application users |
| `CONNECT ANY DATABASE` | Allows the Agent to connect to any database on the instance for autodiscovery (SQL Server 2014+). For SQL Server 2012, you must create the `datadog` user in each database manually. |
| `VIEW SERVER STATE` | Required for collecting query metrics, execution plans, wait stats, and activity |
| `VIEW ANY DEFINITION` | Required for collecting schema/metadata information |

### What to tell the customer

> "We need a dedicated read-only login for the Datadog Agent. This login cannot modify any data — it only reads performance metadata from system views. The permissions are the minimum required for DBM to function. We recommend naming it `datadog` and storing the password in a secrets manager."

### Password security

The docs recommend using [Datadog Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/) to avoid storing passwords in plain text:

```yaml
password: 'ENC[datadog_user_database_password]'
```

In the sandbox, the password is in plain text (`Password2!`) for simplicity. In production, always use encrypted secrets.

---

## 4. Step 2: Install and Configure the Datadog Agent

Once the database login exists, configure the Datadog Agent's SQL Server integration. The config differs depending on whether the Agent runs on **Windows** or **Linux**.

### Config file location

| Platform | Path |
|---|---|
| **Windows** | `C:\ProgramData\Datadog\conf.d\sqlserver.d\conf.yaml` |
| **Linux** | `/etc/datadog-agent/conf.d/sqlserver.d/conf.yaml` |

### Linux configuration (ODBC connector)

This is what the sandbox uses and what customers on Linux hosts will need:

```yaml
init_config:
instances:
  - dbm: true
    host: '<HOSTNAME>,<PORT>'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: odbc
    driver: 'ODBC Driver 18 for SQL Server'
    tags:
      - 'service:<CUSTOM_SERVICE>'
      - 'env:<CUSTOM_ENV>'
```

### Windows configuration (ADO connector)

For customers running the Agent on a Windows host (the most common scenario for SQL Server):

```yaml
init_config:
instances:
  - dbm: true
    host: '<HOSTNAME>,<PORT>'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    tags:
      - 'service:<CUSTOM_SERVICE>'
      - 'env:<CUSTOM_ENV>'
```

To use **Windows Authentication** instead of SQL authentication, set `connection_string: "Trusted_Connection=yes"` and omit `username` and `password`.

### How the sandbox implements this

**File:** `conf.d/sqlserver.d/conf.yaml`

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
```

This file is mounted into the Agent container via `docker-compose.yaml`:

```yaml
volumes:
  - "$PWD/conf.d/sqlserver.d/conf.yaml:/etc/datadog-agent/conf.d/sqlserver.d/conf.yaml"
```

### Key configuration parameters explained

| Parameter | Sandbox Value | What It Does |
|---|---|---|
| `dbm: true` | `true` | **Enables Database Monitoring.** Without this, you only get basic SQL Server metrics. |
| `host` | `ssql,1433` | SQL Server hostname and port. Format is `<host>,<port>` (comma, not colon). |
| `username` | `datadog` | The monitoring login created in Step 1. |
| `password` | `Password2!` | The login password. Use `ENC[...]` in production. |
| `connector` | `odbc` | Connection method. Use `odbc` on Linux, `adodbapi` on Windows. |
| `driver` | `ODBC Driver 18 for SQL Server` | The ODBC driver version installed on the Agent host. Linux only — on Windows use `adoprovider` instead. |
| `adoprovider` | *(not used in sandbox)* | The OLE DB provider on Windows. Use `MSOLEDBSQL19` (v19+) or `MSOLEDBSQL` (v18 and below). |
| `connection_string` | `TrustServerCertificate=yes` | Additional connection options. `TrustServerCertificate=yes` skips cert validation (fine for self-signed certs in dev, review for production). |
| `reported_hostname` | `docker-ssql.local` | Overrides the hostname shown in the Datadog UI (useful for proxied connections or Docker). |
| `database` | `MyDatabase` | Specific database to monitor. Omit this and use `database_autodiscovery: true` to monitor all databases. |

### Connector choice: ODBC vs ADO

| Environment | Recommended Connector | Required Driver | Config |
|---|---|---|---|
| **Linux** | ODBC | [Microsoft ODBC Driver 18](https://learn.microsoft.com/en-us/sql/connect/odbc/linux-mac/installing-the-microsoft-odbc-driver-for-sql-server) | `connector: odbc` + `driver: 'ODBC Driver 18 for SQL Server'` |
| **Windows** | ADO | [Microsoft OLE DB Driver](https://learn.microsoft.com/en-us/sql/connect/oledb/download-oledb-driver-for-sql-server) | `connector: adodbapi` + `adoprovider: MSOLEDBSQL` |

> **Note:** The older providers `SQLOLEDB` and `SQLNCLI` are deprecated by Microsoft and should not be used.

The sandbox runs on Linux (Docker), so it uses ODBC.

### What to tell the customer

> "The key setting is `dbm: true` — this is what enables Database Monitoring on top of the standard SQL Server integration. Without it, you'll only get basic infrastructure metrics. On Linux, you'll use the ODBC connector with the Microsoft ODBC Driver; on Windows, use ADO with the Microsoft OLE DB Driver. The rest of the config is the same on both platforms."

---

## 5. Step 3a: Configure the ODBC Driver (Linux)

**Skip this section if the Agent runs on Windows** — jump to [Step 3b](#6-step-3b-configure-the-ado-driver-windows).

On Linux, the Agent needs the Microsoft ODBC Driver for SQL Server and two config files.

### What the official docs say

1. Install the Microsoft ODBC Driver for SQL Server on the Agent host
2. Copy `odbc.ini` and `odbcinst.ini` into `/opt/datadog-agent/embedded/etc/`

### Installation on the Agent host

```bash
# Example for Debian/Ubuntu
curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg
curl https://packages.microsoft.com/config/debian/12/prod.list | tee /etc/apt/sources.list.d/mssql-release.list
apt-get update
ACCEPT_EULA=Y apt-get install -y msodbcsql18
```

### Configure the ODBC files

**`odbcinst.ini`** — Registers the driver and its library location:

```text
[ODBC Driver 18 for SQL Server]
Description=Microsoft ODBC Driver 18 for SQL Server
Driver=/opt/microsoft/msodbcsql18/lib64/libmsodbcsql-18.3.so.2.1
UsageCount=1
```

**`odbc.ini`** — Defines a data source name (DSN):

```text
[datadog]
Driver=/opt/microsoft/msodbcsql18/lib64/libmsodbcsql-18.3.so.2.1
```

Both files must be placed in `/opt/datadog-agent/embedded/etc/`.

### How the sandbox implements this

**Files:** `datadog_init/odbc.ini` and `datadog_init/odbcinst.ini`

These are mounted into the Agent container:

```yaml
volumes:
  - ./datadog_init/odbc.ini:/opt/datadog-agent/embedded/etc/odbc.ini
  - ./datadog_init/odbcinst.ini:/opt/datadog-agent/embedded/etc/odbcinst.ini
```

### What to tell the customer

> "On Linux, you need to install the Microsoft ODBC Driver 18 for SQL Server on the Agent host. The Agent ships with a built-in ODBC framework, but it needs the Microsoft driver library and the config files (`odbc.ini` and `odbcinst.ini`) placed in `/opt/datadog-agent/embedded/etc/`. The exact library path depends on the OS and driver version — check after installation."

---

## 6. Step 3b: Configure the ADO Driver (Windows)

**Skip this section if the Agent runs on Linux** — you've already covered this in [Step 3a](#5-step-3a-configure-the-odbc-driver-linux).

On Windows, the Agent uses ADO (ActiveX Data Objects) with the Microsoft OLE DB Driver. No ODBC configuration files are needed.

### Install the OLE DB Driver

Download and install the [Microsoft OLE DB Driver for SQL Server](https://learn.microsoft.com/en-us/sql/connect/oledb/download-oledb-driver-for-sql-server) on the Windows host where the Agent runs.

### Agent configuration for Windows

```yaml
init_config:
instances:
  - dbm: true
    host: '<HOSTNAME>,<PORT>'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    tags:
      - 'service:<CUSTOM_SERVICE>'
      - 'env:<CUSTOM_ENV>'
```

### ADO provider versions

| OLE DB Driver Version | `adoprovider` Value |
|---|---|
| Version 19+ | `MSOLEDBSQL19` |
| Version 18 and below | `MSOLEDBSQL` |

### Windows Authentication

If the customer uses Windows/AD authentication instead of SQL authentication:

```yaml
init_config:
instances:
  - dbm: true
    host: '<HOSTNAME>,<PORT>'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    connection_string: "Trusted_Connection=yes"
    # No username or password needed — uses the Agent's Windows service account
```

The Agent's Windows service must run under an account that has been granted the same permissions as the `datadog` login (see Step 1).

### What to tell the customer

> "On Windows, install the Microsoft OLE DB Driver for SQL Server and set `connector: adodbapi` with `adoprovider: MSOLEDBSQL` in the Agent config. No ODBC files are needed. If you prefer Windows Authentication, set `connection_string: 'Trusted_Connection=yes'` and make sure the Agent service account has the required SQL Server permissions."

---

## 7. Step 4: Validate the Setup

After configuring, restart the Agent and verify everything works.

### What the official docs say

> Run the Agent's status subcommand and look for `sqlserver` under the Checks section.

### How to validate

**Linux / Docker (sandbox):**

```bash
docker exec -it datadog-sqlserver agent status | grep -A 20 "sqlserver"
```

**Linux (bare metal):**

```bash
sudo datadog-agent status | grep -A 20 "sqlserver"
```

**Windows (PowerShell as Administrator):**

```powershell
& "C:\Program Files\Datadog\Datadog Agent\bin\agent.exe" status
```

A healthy output looks like:

```
sqlserver (20.2.0)
------------------
  Instance ID: sqlserver:f43453c8cf7aa19a [OK]
  Configuration Source: file:/etc/datadog-agent/conf.d/sqlserver.d/conf.yaml
  Total Runs: 115
  Metric Samples: Last Run: 261, Total: 30,270
  Database Monitoring Activity Samples: Last Run: 1, Total: 169
  Database Monitoring Metadata Samples: Last Run: 1, Total: 6
  Database Monitoring Query Metrics: Last Run: 1, Total: 27
  Database Monitoring Query Samples: Last Run: 5, Total: 43
```

### What each line means for the customer

| Line | What to Check |
|---|---|
| `[OK]` | The check is running without errors. If you see `[ERROR]`, there's a connection or permission issue. |
| `Metric Samples` | Standard SQL Server metrics (buffer cache, connections, etc.) are being collected. |
| `Activity Samples` | DBM is capturing what's currently running on the database. |
| `Query Metrics` | DBM is collecting aggregated query performance data. |
| `Query Samples` | DBM is capturing individual query executions with plans. |
| `Metadata Samples` | Schema and database metadata is being sent. |

### What to tell the customer

> "After setup, run `agent status` and look for the `sqlserver` check. You want to see `[OK]` and non-zero counts for all the Database Monitoring lines. If any show zero or there's an error, we'll troubleshoot the connection or permissions. Data should start appearing in the Datadog UI within 2-5 minutes."

---

## 8. Optional: Custom Queries

The Agent can run arbitrary SQL statements and expose results as Datadog metrics and tags.

### What the official docs say

```yaml
custom_queries:
  - query: SELECT age, salary, hours_worked, name FROM hr.employees;
    columns:
      - name: custom.employee_age
        type: gauge
      - name: custom.employee_salary
        type: gauge
      - name: custom.employee_hours
        type: count
      - name: name
        type: tag
```

### How the sandbox implements this

**File:** `conf.d/sqlserver.d/conf.yaml` (lines 17-27)

```yaml
custom_queries:
  - query: EXEC GetTopEmployee
    columns:
    - name: EmployeeID
      type: count
    - name: FirstName
      type: tag
    - name: LastName
      type: tag
    - name: HireDate
      type: tag
```

This runs the stored procedure `GetTopEmployee` on every check interval and:
- Reports `EmployeeID` as a count metric
- Adds `FirstName`, `LastName`, and `HireDate` as tags on that metric

The stored procedure itself (defined in `init.sql`) simply returns the first employee:

```sql
CREATE PROCEDURE GetTopEmployee
AS
BEGIN
    SELECT TOP 1 * FROM Employees ORDER BY EmployeeID;
END;
```

The `datadog` user needs `EXECUTE` permission on the stored procedure:

```sql
GRANT EXECUTE ON GetTopEmployee TO datadog;
```

### What to tell the customer

> "Custom queries let you turn any SQL result into a Datadog metric. This is useful for business-level KPIs — for example, monitoring the count of pending orders, active users, or queue depth. Each column in the result maps to either a metric (gauge, count, rate) or a tag. The query runs on every Agent check interval (default ~15 seconds)."

---

## 9. Optional: Reported Hostname for Proxied Connections

### What the official docs say

> If the Agent must connect to a database host through a remote proxy, use the `reported_hostname` option to set a custom override.

### How the sandbox implements this

```yaml
reported_hostname: docker-ssql.local
```

In the sandbox, the Agent connects to `ssql` (a Docker network hostname), but the UI shows `docker-ssql.local` as the database host name. Without this, the UI would show the Docker container ID.

### What to tell the customer

> "If the Agent connects through a proxy or load balancer, set `reported_hostname` to the actual database hostname so it appears correctly in the Datadog UI. This is also useful in Docker/Kubernetes environments where container hostnames aren't meaningful."

---

## 10. Optional: Advanced Configurations

These are additional configurations from the [official docs](https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/) that aren't demonstrated in the sandbox but are common in production.

### AlwaysOn Availability Groups

For customers using SQL Server AlwaysOn, install the Agent on **each replica** and enable AG/FCI metrics:

```yaml
instances:
  - dbm: true
    host: '<REPLICA_HOSTNAME>,1433'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    database_metrics:
      ao_metrics:
        enabled: true       # Availability Group metrics
      fci_metrics:
        enabled: true       # Failover Cluster Instance metrics
```

> **Important:** Install one Agent per replica. Do not connect through the AG listener, as this prevents collecting host-level infrastructure metrics (CPU, memory, disk) for each individual replica.

### SQL Server Agent Jobs Monitoring (Agent v7.57+)

For customers who use SQL Server Agent jobs (not available on Azure SQL Database):

```yaml
instances:
  - dbm: true
    host: '<HOSTNAME>,1433'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    agent_jobs:
      enabled: true
      collection_interval: 15
      history_row_limit: 10000
```

This requires the `datadog` user to have `SELECT` on `msdb` (see [Step 1](#3-step-1-grant-the-agent-access-database-side)).

### Schema Collection (Agent v7.56+, SQL Server 2017+)

To collect database schema information and display it in the DBM UI:

```yaml
instances:
  - dbm: true
    host: '<HOSTNAME>,1433'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    database_autodiscovery: true
    collect_schemas:
      enabled: true
    database_metrics:
      index_usage_metrics:
        enabled: true         # Optional: index usage stats
```

> **Note:** For Agent v7.68 and below, use `schemas_collection` instead of `collect_schemas`.

### One Agent Monitoring Multiple SQL Server Hosts

A single Agent can monitor up to 30 database instances. Create one instance block per host:

```yaml
init_config:
instances:
  - dbm: true
    host: 'sql-primary.example.com,1433'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    tags:
      - 'env:prod'
      - 'service:payments'
  - dbm: true
    host: 'sql-replica-1.example.com,1433'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    tags:
      - 'env:prod'
      - 'service:payments'
```

> Datadog recommends no more than 30 instances per Agent. Benchmark: one `t4g.medium` EC2 (2 CPU, 4GB RAM) can monitor 30 `db.t3.medium` RDS instances.

### SQL Server Browser Service / Named Instances

For Named Instances, set `port: 0` to let the Agent auto-detect the port via SQL Server Browser Service (Agent v7.41+):

```yaml
instances:
  - host: '<HOSTNAME>\<INSTANCE_NAME>'
    port: 0
```

---

## 11. Sandbox vs. Production: Key Differences

| Aspect | Sandbox | Production |
|---|---|---|
| **Password storage** | Plain text in YAML files | Use [Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/) (`ENC[...]`) |
| **Agent installation** | Docker container alongside SQL Server | Install directly on the SQL Server host (recommended) or a dedicated monitoring host |
| **ODBC driver** | Installed in Docker image at build time | Install on the host via Microsoft's package repo |
| **SQL Server access** | Docker network (automatic DNS) | Ensure firewall allows Agent -> SQL Server on port 1433 |
| **TrustServerCertificate** | `yes` (self-signed cert in Docker) | Review with customer — should be `no` if using proper TLS certificates |
| **Log level** | `debug` (for sandbox visibility) | `info` (default) in production to reduce noise |
| **`database` setting** | Set to `MyDatabase` | Consider using `database_autodiscovery: true` to monitor all databases |
| **`azure` block** | Present for testing — not relevant for self-hosted | Remove entirely for self-hosted; only needed for Azure SQL |
| **msdb permissions** | Commented out (not needed for this sandbox) | Enable if using Log Shipping Monitoring (Agent 7.50+) or SQL Server Agent Monitoring (Agent 7.57+) |

---

## 12. Quick Reference: Docs-to-Sandbox Mapping

This table maps each step from the [official documentation](https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/) to the corresponding file in the sandbox:

| Official Docs Step | Sandbox File | What It Does |
|---|---|---|
| **"Grant the Agent Access"** — Create `datadog` login and grant permissions | `sqlserver_init/init.sql` (lines 1-21) | Creates the `datadog` login with `VIEW SERVER STATE`, `VIEW ANY DEFINITION`, and `CONNECT ANY DATABASE` |
| **"Install the Agent"** — Create `conf.d/sqlserver.d/conf.yaml` | `conf.d/sqlserver.d/conf.yaml` | Configures the SQL Server integration with `dbm: true`, connection details, and custom queries |
| **"ODBC Driver"** — Install driver and copy `odbc.ini`/`odbcinst.ini` | `datadog_init/odbc.ini` + `datadog_init/odbcinst.ini` | Registers ODBC Driver 18 for SQL Server in the Agent's embedded environment |
| **"Validate"** — Run `agent status` | `docker exec -it datadog-sqlserver agent status` | Confirms the check is running with `[OK]` and DBM samples are being collected |
| **"Custom Queries"** — Run SQL and expose as metrics | `conf.d/sqlserver.d/conf.yaml` (lines 17-27) | Runs `EXEC GetTopEmployee` and maps results to metrics/tags |
| **"Reported Hostname"** — Override hostname in UI | `conf.d/sqlserver.d/conf.yaml` (line 7) | Sets `reported_hostname: docker-ssql.local` so the Docker container appears with a readable name |

---

## 13. Troubleshooting Checklist

If the customer hits issues, walk through these checks:

### Connection errors

- [ ] Can the Agent host reach SQL Server on port 1433?
  - **Linux:** `telnet <host> 1433` or `nc -zv <host> 1433`
  - **Windows:** `Test-NetConnection -ComputerName <host> -Port 1433`
- [ ] Is the correct driver installed?
  - **Linux:** Check ODBC driver exists at `/opt/microsoft/msodbcsql18/`
  - **Windows:** Check OLE DB Driver is installed via Programs & Features or `Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\MSOLEDBSQL'`
- [ ] (Linux only) Are `odbc.ini` and `odbcinst.ini` in `/opt/datadog-agent/embedded/etc/`?
- [ ] Is `TrustServerCertificate` set correctly for the environment?
- [ ] (Windows only) If using Windows Authentication, is the Agent service running under an account with SQL Server access?

### Permission errors

- [ ] Does the `datadog` login exist? (`SELECT name FROM sys.server_principals WHERE name = 'datadog'`)
- [ ] Does the `datadog` user exist in the target database? (`USE <db>; SELECT name FROM sys.database_principals WHERE name = 'datadog'`)
- [ ] Were all three grants applied? (`VIEW SERVER STATE`, `VIEW ANY DEFINITION`, `CONNECT ANY DATABASE`)

### DBM not showing data

- [ ] Is `dbm: true` set in the config?
- [ ] Is the Agent version 7.41.0 or newer?
- [ ] Run `agent status` — are the "Database Monitoring" lines showing non-zero counts?
- [ ] Wait 2-5 minutes after setup — data takes time to appear in the UI
- [ ] Check the Agent logs for errors: `agent flare --local` and review

### Custom queries not working

- [ ] Does the `datadog` user have `EXECUTE` permission on the stored procedure?
- [ ] Does the column count in the YAML match the number of columns returned by the query?
- [ ] Are column types valid? (`gauge`, `count`, `rate`, `tag`, `tag_list`)

---

## Summary: The Setup in 4 Steps

When explaining to a customer, the setup boils down to:

1. **Create a `datadog` login on SQL Server** with read-only monitoring permissions (`VIEW SERVER STATE`, `VIEW ANY DEFINITION`, `CONNECT ANY DATABASE`)

2. **Install the database driver on the Agent host:**
   - **Windows:** Install the [Microsoft OLE DB Driver for SQL Server](https://learn.microsoft.com/en-us/sql/connect/oledb/download-oledb-driver-for-sql-server)
   - **Linux:** Install the [Microsoft ODBC Driver 18](https://learn.microsoft.com/en-us/sql/connect/odbc/linux-mac/installing-the-microsoft-odbc-driver-for-sql-server) and copy `odbc.ini`/`odbcinst.ini` to `/opt/datadog-agent/embedded/etc/`

3. **Configure the Agent integration** at `conf.d/sqlserver.d/conf.yaml` with `dbm: true`, the connection details, and the `datadog` user credentials:
   - **Windows:** Use `connector: adodbapi` + `adoprovider: MSOLEDBSQL`
   - **Linux:** Use `connector: odbc` + `driver: 'ODBC Driver 18 for SQL Server'`

4. **Restart the Agent and validate** with `agent status` — look for `[OK]` and non-zero DBM sample counts

Data should appear in the Datadog Database Monitoring UI within 2-5 minutes.

> **Official Docs:** https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/
