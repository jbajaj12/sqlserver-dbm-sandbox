# Enabling DBM on an Existing SQL Server Integration

This guide is for customers who **already have the Datadog SQL Server integration running** (they see `sqlserver.*` metrics in Datadog) but **do not have Database Monitoring (DBM) enabled yet**.

This is a much simpler process than a fresh setup — the Agent, driver, and connectivity are already working. The main changes are: (1) grant additional permissions to the monitoring user, (2) add `dbm: true` to the config, and (3) restart the Agent.

> **Official Docs:** [Setting Up DBM for self-hosted SQL Server](https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/)

---

## What the Customer Already Has

Since the integration is already connected, the following should already be in place:

- Datadog Agent installed and running
- SQL Server integration config at `conf.d/sqlserver.d/conf.yaml`
- A monitoring user (often `datadog`) with basic connectivity to SQL Server
- ODBC driver (Linux) or OLE DB driver (Windows) already installed
- Network access from Agent to SQL Server on port 1433
- `sqlserver.*` metrics visible in Datadog (buffer cache, connections, etc.)

**What they're missing:** `dbm: true` in the config, and possibly some permissions on the SQL Server side.

---

## Step 1: Verify and Upgrade Permissions

The basic SQL Server integration only needs `CONNECT` and `VIEW SERVER STATE`. DBM requires **additional permissions** to collect query metrics, execution plans, and schema metadata.

### Check what permissions already exist

Have the customer run this on their SQL Server to see what the monitoring user currently has:

```sql
-- Check if the datadog login exists
SELECT name, type_desc, create_date FROM sys.server_principals WHERE name = 'datadog';
GO

-- Check server-level permissions
SELECT perm.permission_name, perm.state_desc
FROM sys.server_permissions perm
JOIN sys.server_principals prin ON perm.grantee_principal_id = prin.principal_id
WHERE prin.name = 'datadog';
GO
```

### Grant the additional permissions needed for DBM

If any of these are missing, run them:

```sql
-- Required for DBM (may already exist from basic integration)
GRANT VIEW SERVER STATE to datadog;
GO

-- Required for DBM (often missing from basic integration setups)
GRANT VIEW ANY DEFINITION to datadog;
GO

-- Required for DBM on SQL Server 2014+ (often missing)
GRANT CONNECT ANY DATABASE to datadog;
GO
```

### Quick reference: Basic Integration vs. DBM permissions

| Permission | Basic Integration | DBM Required | Purpose |
|---|---|---|---|
| `VIEW SERVER STATE` | Yes | Yes | Query metrics, wait stats, activity |
| `VIEW ANY DEFINITION` | Sometimes | **Yes** | Schema/metadata collection |
| `CONNECT ANY DATABASE` | No | **Yes** (2014+) | Auto-discover and connect to all databases |
| `SELECT on msdb` | No | Optional | SQL Server Agent Jobs monitoring (Agent v7.57+), Log Shipping monitoring (Agent v7.50+) |

### For SQL Server 2012 only

`CONNECT ANY DATABASE` is not available on SQL Server 2012. Instead, manually create the `datadog` user in each database:

```sql
USE [database_name];
CREATE USER datadog FOR LOGIN datadog;
GO
```

### What to tell the customer

> "Your monitoring user already has some permissions from the existing integration. For DBM, we need to add `VIEW ANY DEFINITION` and `CONNECT ANY DATABASE`. These are read-only permissions — they let the Agent see query plans and schema metadata across all databases. No data can be modified."

---

## Step 2: Check the Agent Version

DBM requires **Agent version 7.41.0 or newer**. The customer may be on an older version if the integration was set up a while ago.

### Check current version

**Linux:**

```bash
datadog-agent version
```

**Windows (PowerShell):**

```powershell
& "C:\Program Files\Datadog\Datadog Agent\bin\agent.exe" version
```

**Docker:**

```bash
docker exec -it <agent-container> agent version
```

If the version is below 7.41.0, the Agent must be upgraded before enabling DBM. See the [Agent upgrade docs](https://docs.datadoghq.com/agent/guide/agent-v6-python-3/).

### Recommended minimum versions for advanced features

| Feature | Minimum Agent Version |
|---|---|
| DBM (basic) | 7.41.0 |
| Log Shipping Monitoring | 7.50.0 |
| Schema Collection | 7.56.0 |
| SQL Server Agent Jobs Monitoring | 7.57.0 |

---

## Step 3: Update the Agent Config

The customer needs to edit their existing `conf.d/sqlserver.d/conf.yaml`. The key change is **one line**: adding `dbm: true`.

### Locate the config file

| Platform | Path |
|---|---|
| **Linux** | `/etc/datadog-agent/conf.d/sqlserver.d/conf.yaml` |
| **Windows** | `C:\ProgramData\Datadog\conf.d\sqlserver.d\conf.yaml` |
| **Docker** | Mounted volume or `/etc/datadog-agent/conf.d/sqlserver.d/conf.yaml` inside the container |

### Before (basic integration only)

The customer's existing config likely looks something like this:

```yaml
init_config:

instances:
  - host: 'sql-prod-01.example.com,1433'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    tags:
      - 'env:prod'
      - 'service:payments'
```

### After (DBM enabled)

Add `dbm: true` to the instance. That's the only required change:

```yaml
init_config:

instances:
  - dbm: true                                          # <-- ADD THIS LINE
    host: 'sql-prod-01.example.com,1433'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    tags:
      - 'env:prod'
      - 'service:payments'
```

### Optional but recommended additions

While editing the config, consider also adding:

```yaml
instances:
  - dbm: true
    host: 'sql-prod-01.example.com,1433'
    username: datadog
    password: 'ENC[datadog_user_database_password]'
    connector: adodbapi
    adoprovider: MSOLEDBSQL
    database_autodiscovery: true                        # Monitor all databases (not just one)
    collect_schemas:                                     # Agent v7.56+, SQL Server 2017+
      enabled: true
    tags:
      - 'env:prod'
      - 'service:payments'
```

### What NOT to change

- Do **not** change the `connector`, `driver`, `adoprovider`, `host`, `username`, or `password` — these are already working
- Do **not** change the `tags` — keep their existing tagging
- Do **not** remove any existing custom queries — they'll continue to work alongside DBM

### What to tell the customer

> "The only required change to your config is adding one line: `dbm: true`. Everything else in your existing config stays the same. Your current metrics and custom queries will continue to work. DBM adds query-level visibility on top of what you already have."

---

## Step 4: Restart the Agent

After updating the config:

**Linux:**

```bash
sudo systemctl restart datadog-agent
```

**Windows (PowerShell as Administrator):**

```powershell
Restart-Service -Name datadogagent
```

**Docker:**

```bash
docker restart <agent-container>
```

---

## Step 5: Validate DBM is Working

### Run agent status

**Linux:**

```bash
sudo datadog-agent status | grep -A 25 "sqlserver"
```

**Windows (PowerShell):**

```powershell
& "C:\Program Files\Datadog\Datadog Agent\bin\agent.exe" status
```

Then look for the `sqlserver` section.

### What to look for: Before vs. After

**Before (basic integration — no DBM):**

```
sqlserver (20.2.0)
------------------
  Instance ID: sqlserver:abc123 [OK]
  Metric Samples: Last Run: 180, Total: 5,400
  Events: Last Run: 0, Total: 0
  Service Checks: Last Run: 2, Total: 60
```

Notice: no "Database Monitoring" lines at all.

**After (DBM enabled):**

```
sqlserver (20.2.0)
------------------
  Instance ID: sqlserver:abc123 [OK]
  Metric Samples: Last Run: 261, Total: 30,270
  Events: Last Run: 0, Total: 0
  Database Monitoring Activity Samples: Last Run: 1, Total: 169
  Database Monitoring Metadata Samples: Last Run: 1, Total: 6
  Database Monitoring Query Metrics: Last Run: 1, Total: 27
  Database Monitoring Query Samples: Last Run: 5, Total: 43
  Service Checks: Last Run: 2, Total: 344
```

The key difference: **4 new "Database Monitoring" lines** with non-zero counts.

| New Line | What It Means |
|---|---|
| `Activity Samples` | Snapshots of active queries, wait events, blocking sessions |
| `Metadata Samples` | Database/schema metadata sent to enrich the UI |
| `Query Metrics` | Aggregated query performance stats (powers the Query Metrics page) |
| `Query Samples` | Individual query executions with execution plans (powers the Query Samples page) |

### If you see errors instead

| Error | Likely Cause | Fix |
|---|---|---|
| `permission denied` or `VIEW SERVER STATE` | Missing permissions | Run the GRANT statements from Step 1 |
| `Login failed for user 'datadog'` | Wrong password or login doesn't exist | Verify login: `SELECT name FROM sys.server_principals WHERE name = 'datadog'` |
| DBM lines show `0` counts | Agent too old, or just started | Check Agent version (needs 7.41.0+), wait 2-3 minutes |
| `ODBC driver not found` | Driver issue (Linux) | Verify `/opt/microsoft/msodbcsql18/` exists and `odbc.ini`/`odbcinst.ini` are correct |

---

## Step 6: Verify in the Datadog UI

After 2-5 minutes, check the Datadog UI:

1. **Database Monitoring** page (`/databases`) — the SQL Server host should appear
2. **Query Metrics** tab — shows aggregated query stats (execution count, avg duration, etc.)
3. **Query Samples** tab — shows individual query executions with execution plans
4. **Database Hosts** tab — shows overall database health, connections, and resource usage

### What to tell the customer

> "Once you see the 'Database Monitoring' lines in agent status, give it 2-5 minutes and then check the Database Monitoring page in Datadog. You should see your SQL Server host listed with query metrics flowing in. The existing `sqlserver.*` metrics you were already collecting will continue to work — DBM adds a new layer of query-level visibility on top."

---

## Summary: The 3 Changes

For a customer with an existing SQL Server integration, enabling DBM is just:

| Step | What to Do | Time |
|---|---|---|
| **1. Permissions** | Run `GRANT VIEW ANY DEFINITION to datadog` and `GRANT CONNECT ANY DATABASE to datadog` on SQL Server | 1 minute |
| **2. Config** | Add `dbm: true` to the existing `conf.d/sqlserver.d/conf.yaml` | 1 minute |
| **3. Restart** | Restart the Datadog Agent | 30 seconds |

That's it. No new drivers, no new users, no new network rules. Data appears in the DBM UI within 2-5 minutes.

---

## Appendix: Full Diff of Config Changes

For customers who want to see the exact diff:

```diff
 init_config:

 instances:
-  - host: 'sql-prod-01.example.com,1433'
+  - dbm: true
+    host: 'sql-prod-01.example.com,1433'
     username: datadog
     password: 'ENC[datadog_user_database_password]'
     connector: adodbapi
     adoprovider: MSOLEDBSQL
     tags:
       - 'env:prod'
       - 'service:payments'
```

And the SQL permissions:

```sql
-- Run these on the SQL Server (only if not already granted)
GRANT VIEW ANY DEFINITION to datadog;
GO
GRANT CONNECT ANY DATABASE to datadog;
GO
```

> **Official Docs:** https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/
