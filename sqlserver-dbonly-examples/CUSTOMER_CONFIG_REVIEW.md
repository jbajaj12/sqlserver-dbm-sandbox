# Customer Config Review: Enabling DBM on Existing SQL Server Integration

This document analyzes the customer's current SQL Server integration config and provides the exact changes needed to enable Database Monitoring (DBM).

> **Customer environment:** Windows Server 2016 Datacenter
>
> **Official Docs:** [Setting Up DBM for self-hosted SQL Server](https://docs.datadoghq.com/database_monitoring/setup_sql_server/selfhosted/)

---

## Customer's Current Config

```yaml
init_config: {}
instances:
  - adoprovider: "MSOLEDBSQL"
    autodiscovery_db_service_check: true
    connector: "odbc"
    database_autodiscovery: true
    database_metrics:
      ao_metrics:
        enabled: true
      index_usage_metrics:
        enabled: true
    driver: "ODBC Driver 13 for SQL Server"
    host: "192.168.25.155"
    password: "**********"
    procedure_metrics:
      enabled: true
    query_activity:
      enabled: true
    query_metrics:
      enabled: true
    tags: ["env:QA", "role:sqlserver"]
    username: "datadog"
```

---

## Analysis

### The critical missing piece

**`dbm: true` is not set.** Without this top-level flag, Database Monitoring is not enabled. Even though the customer has `query_metrics`, `query_activity`, and `procedure_metrics` manually set to `enabled: true`, those are sub-features that only activate when `dbm: true` is present. Right now those settings are being ignored.

### Issues found

| Setting | Current Value | Issue | Severity |
|---|---|---|---|
| `dbm` | Not set | **DBM is not enabled.** This is the only required change. | Critical |
| `driver` | `ODBC Driver 13 for SQL Server` | Very outdated (2016, EOL). Recommend upgrading to Driver 17 or 18. May cause compatibility issues with newer Agent versions. | High |
| `connector` + `adoprovider` | `connector: odbc` + `adoprovider: MSOLEDBSQL` | Conflicting. `connector: odbc` means the Agent uses ODBC, so `adoprovider` is completely ignored. Not harmful, but confusing. Remove `adoprovider` to avoid confusion. | Low |
| `host` | `192.168.25.155` | No port specified. Defaults to 1433 which is probably fine, but the docs recommend the `host,port` format explicitly. | Low |

### What's already good

- `database_autodiscovery: true` -- monitoring all databases, not just one
- `ao_metrics: enabled: true` -- AlwaysOn Availability Group metrics collected
- `index_usage_metrics: enabled: true` -- index usage stats collected
- `procedure_metrics: enabled: true` -- ready for stored procedure monitoring
- `query_activity` and `query_metrics` set to `enabled: true` -- correct intent, just needs `dbm: true` to activate
- Dedicated `datadog` user
- Tags applied (`env:QA`, `role:sqlserver`)

---

## Recommended Updated Config

Every change is marked with a comment:

```yaml
init_config:

instances:
  - dbm: true                                          # ADD: enables Database Monitoring
    host: "192.168.25.155,1433"                        # CHANGED: explicit port recommended
    username: "datadog"
    password: "ENC[datadog_user_database_password]"     # CHANGED: use secrets management in prod
    connector: "odbc"
    driver: "ODBC Driver 18 for SQL Server"            # CHANGED: upgrade from Driver 13
    database_autodiscovery: true
    autodiscovery_db_service_check: true
    database_metrics:
      ao_metrics:
        enabled: true
      index_usage_metrics:
        enabled: true
    collect_schemas:                                     # ADD: schema collection (Agent 7.56+, SQL Server 2017+)
      enabled: true
    procedure_metrics:
      enabled: true
    query_activity:
      enabled: true
    query_metrics:
      enabled: true
    tags:
      - "env:QA"
      - "role:sqlserver"
```

### Changes summary

| # | Change | Why |
|---|---|---|
| 1 | Add `dbm: true` | **Required.** This is the switch that turns on DBM. Without it, nothing else works. |
| 2 | Upgrade `driver` from 13 to 18 | Driver 13 is EOL. Driver 18 has better TLS support, performance, and compatibility with the current Agent. |
| 3 | Remove `adoprovider: MSOLEDBSQL` | It's ignored when `connector: odbc`. Removing it avoids confusion. |
| 4 | Add explicit port to `host` | Best practice per the docs. Avoids reliance on default port assumption. |
| 5 | Add `collect_schemas` | Optional but recommended -- shows schema info in the DBM UI. Requires Agent v7.56+ and SQL Server 2017+. Confirm the SQL Server version before enabling. |

### Diff view

```diff
-init_config: {}
+init_config:

 instances:
-  - adoprovider: "MSOLEDBSQL"
-    autodiscovery_db_service_check: true
+  - dbm: true
+    host: "192.168.25.155,1433"
+    username: "datadog"
+    password: "ENC[datadog_user_database_password]"
     connector: "odbc"
+    driver: "ODBC Driver 18 for SQL Server"
     database_autodiscovery: true
+    autodiscovery_db_service_check: true
     database_metrics:
       ao_metrics:
         enabled: true
       index_usage_metrics:
         enabled: true
-    driver: "ODBC Driver 13 for SQL Server"
-    host: "192.168.25.155"
-    password: "**********"
+    collect_schemas:
+      enabled: true
     procedure_metrics:
       enabled: true
     query_activity:
       enabled: true
     query_metrics:
       enabled: true
-    tags: ["env:QA", "role:sqlserver"]
-    username: "datadog"
+    tags:
+      - "env:QA"
+      - "role:sqlserver"
```

---

## Action Items for the Customer

### 1. Upgrade the ODBC driver (if still on Driver 13)

This must happen on the Windows host where the Agent runs **before** changing the config.

**Check what's currently installed (PowerShell):**

```powershell
Get-OdbcDriver | Where-Object Name -like '*SQL Server*'
```

Or open the ODBC Data Source Administrator (`odbcad32.exe`) and check the Drivers tab.

**Install Driver 18:**

Download the MSI installer from Microsoft's [ODBC Driver for SQL Server download page](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server) and run it. No reboot is typically required.

After installation, verify the driver appears:

```powershell
Get-OdbcDriver | Where-Object Name -like '*18*'
```

> **Note:** If the customer cannot upgrade the driver right now, they can still enable DBM with Driver 13 -- just keep `driver: "ODBC Driver 13 for SQL Server"`. The driver upgrade can happen later as a separate change.

### 2. Verify permissions on SQL Server

**Check current permissions:**

```sql
-- Check if the datadog login exists
SELECT name, type_desc, create_date
FROM sys.server_principals
WHERE name = 'datadog';
GO

-- Check server-level permissions
SELECT perm.permission_name, perm.state_desc
FROM sys.server_permissions perm
JOIN sys.server_principals prin ON perm.grantee_principal_id = prin.principal_id
WHERE prin.name = 'datadog';
GO
```

**Grant anything missing for DBM:**

```sql
GRANT VIEW SERVER STATE to datadog;
GO
GRANT VIEW ANY DEFINITION to datadog;
GO
GRANT CONNECT ANY DATABASE to datadog;
GO
```

**Quick reference -- what each permission does:**

| Permission | Basic Integration | DBM Required | Purpose |
|---|---|---|---|
| `VIEW SERVER STATE` | Yes | Yes | Query metrics, wait stats, activity |
| `VIEW ANY DEFINITION` | Sometimes | **Yes** | Schema/metadata collection |
| `CONNECT ANY DATABASE` | No | **Yes** (2014+) | Auto-discover and connect to all databases |
| `SELECT on msdb` | No | Optional | SQL Server Agent Jobs monitoring (Agent v7.57+) |

### 3. Check the Agent version

DBM requires Agent **7.41.0+**. Advanced features need higher versions:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" version
```

| Feature | Minimum Agent Version | SQL Server Requirement |
|---|---|---|
| DBM (basic) | 7.41.0 | 2014+ |
| Log Shipping Monitoring | 7.50.0 | 2014+ |
| Schema Collection (`collect_schemas`) | 7.56.0 | **2017+** |
| SQL Server Agent Jobs Monitoring | 7.57.0 | 2014+ |

> **Important:** Windows Server 2016 Datacenter does not tell us the SQL Server version. Confirm the SQL Server version (`SELECT @@VERSION`) before enabling `collect_schemas` -- it requires SQL Server 2017 or later. If the customer is running SQL Server 2016, remove the `collect_schemas` block from the config.

### 4. Update the config file

Edit `C:\ProgramData\Datadog\conf.d\sqlserver.d\conf.yaml` with the recommended config above.

### 5. Restart the Agent

**PowerShell (run as Administrator):**

```powershell
Restart-Service -Name datadogagent
```

Or use the **Datadog Agent Manager** GUI (accessible from the system tray or Start Menu).

### 6. Validate

**PowerShell:**

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
```

Or open the **Datadog Agent Manager** GUI and check the Status tab. Look for the `sqlserver` section:

**What success looks like:**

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

The 4 "Database Monitoring" lines with non-zero counts confirm DBM is active.

**What failure looks like and how to fix:**

| Symptom | Likely Cause | Fix |
|---|---|---|
| `[ERROR]` instead of `[OK]` | Connection or authentication issue | Verify host, port, username, password, driver |
| `permission denied` | Missing SQL Server permissions | Run the GRANT statements from Step 2 |
| DBM lines show `0` counts | Agent just started, or version too old | Wait 2-3 minutes; check Agent version >= 7.41.0 |
| No DBM lines at all | `dbm: true` not set | Verify the config file has `dbm: true` and the Agent was restarted |
| `ODBC driver not found` | Driver 18 not installed, or not registered | Run `Get-OdbcDriver` in PowerShell to check; reinstall if needed (see Step 1) |

### 7. Verify in the Datadog UI

After 2-5 minutes:

1. **Database Monitoring** page (`/databases`) -- the SQL Server host should appear
2. **Query Metrics** tab -- aggregated query performance stats
3. **Query Samples** tab -- individual query executions with execution plans
4. **Database Hosts** tab -- overall database health

---

## Notes on the AlwaysOn Setup

The customer has `ao_metrics: enabled: true`, which means they're using AlwaysOn Availability Groups. Important considerations:

- **Install the Agent on each replica** -- do not rely solely on connecting through the AG listener
- Each replica reports its own infrastructure metrics (CPU, memory, disk) alongside SQL Server telemetry
- The AG listener can be used as a fallback, but host-level metrics won't be associated with individual replicas
- With `dbm: true`, each replica will also report its own query metrics and samples

If the customer has multiple replicas, each one needs its own instance block in the config (or a separate Agent on each host).
