# Troubleshooting SQL Server Error Log Collection

This guide helps resolve common issues when configuring the Datadog Agent to collect SQL Server error logs on **Windows**. The most frequently encountered error is:

```
Warning: Error: could not find any file matching pattern E:\Program Files\Microsoft SQL Server\MSSQL14.MSSQLSERVER\MSSQL\Log\ERRORL*,
check that all its subdirectories are executable
```

> **Official Docs:** [SQL Server Log Collection](https://docs.datadoghq.com/integrations/sqlserver/?tab=host#log-collection)

---

## Table of Contents

1. [Understanding the Error](#1-understanding-the-error)
2. [Step 1: Verify the Actual Error Log Path](#2-step-1-verify-the-actual-error-log-path)
3. [Step 2: Fix Permissions on the Log Directory](#3-step-2-fix-permissions-on-the-log-directory)
4. [Step 3: Fix the Agent Log Config YAML](#4-step-3-fix-the-agent-log-config-yaml)
5. [Step 4: Enable Log Collection in the Agent](#5-step-4-enable-log-collection-in-the-agent)
6. [Step 5: Restart and Validate](#6-step-5-restart-and-validate)
7. [Common Mistakes and Fixes](#7-common-mistakes-and-fixes)
8. [Reference: SQL Server Version to Instance Path](#8-reference-sql-server-version-to-instance-path)

---

## 1. Understanding the Error

The error `could not find any file matching pattern ... check that all its subdirectories are executable` means one of three things:

| Cause | Likelihood | How to Confirm |
|---|---|---|
| **The path doesn't exist** — wrong drive, instance name, or version number | High | Browse to the path in File Explorer or run `dir` |
| **Permissions** — the Agent service account can't read the directory | High | Check ACLs on the Log folder |
| **No error log files present** — SQL Server hasn't written any yet | Low | Check if SQL Server is running and the instance is correct |

The hint "check that all its subdirectories are executable" is the Datadog Agent's generic message when it can't access a path — on Windows this almost always means a **permissions issue**, not an "executable" issue.

---

## 2. Step 1: Verify the Actual Error Log Path

The most common cause is that the path in the Agent config doesn't match where SQL Server actually writes its error logs.

### Find the real path

**Option A: SQL Query (recommended)**

Run this on the SQL Server instance:

```sql
SELECT SERVERPROPERTY('ErrorLogFileName') AS ErrorLogPath;
```

This returns the full path, e.g.:

```
E:\Program Files\Microsoft SQL Server\MSSQL14.MSSQLSERVER\MSSQL\Log\ERRORLOG
```

**Option B: SQL Server Configuration Manager**

1. Open SQL Server Configuration Manager
2. Right-click the SQL Server service → Properties → Startup Parameters
3. Look for the `-e` parameter — its value is the error log path

**Option C: PowerShell**

```powershell
# List error log files to confirm they exist at the expected path
Get-ChildItem "E:\Program Files\Microsoft SQL Server\MSSQL14.MSSQLSERVER\MSSQL\Log\ERRORLOG*"
```

### Common path mismatches

| What's Wrong | Example |
|---|---|
| **Wrong drive letter** | Path says `E:\` but SQL Server is installed on `C:\` |
| **Wrong version number** | Path says `MSSQL14` (2017) but the server is actually `MSSQL15` (2019) |
| **Wrong instance name** | Path says `MSSQLSERVER` (default instance) but it's a named instance like `SQL2017` |
| **Custom install path** | SQL Server was installed to a non-default directory entirely |

### What to tell the customer

> "Run `SELECT SERVERPROPERTY('ErrorLogFileName')` on your SQL Server — this gives you the exact path where error logs are written. Copy that path into the Agent config and append `*` to the filename to pick up all rotated logs (e.g., `ERRORLOG*`)."

---

## 3. Step 2: Fix Permissions on the Log Directory

Even if the path is correct, the Datadog Agent service may not have permission to read the SQL Server log directory. By default, this directory is restricted to the SQL Server service account and local Administrators.

### Check what account the Agent runs as

```powershell
Get-WmiObject Win32_Service -Filter "Name='datadogagent'" | Select-Object Name, StartName
```

This typically returns `ddagentuser` (the default service account created during Agent installation).

### Check current permissions on the Log directory

```powershell
icacls "E:\Program Files\Microsoft SQL Server\MSSQL14.MSSQLSERVER\MSSQL\Log"
```

If `ddagentuser` is not listed in the output, the Agent can't read the directory.

### Grant read access

```powershell
icacls "E:\Program Files\Microsoft SQL Server\MSSQL14.MSSQLSERVER\MSSQL\Log" /grant ddagentuser:(OI)(CI)R
```

| Flag | Meaning |
|---|---|
| `(OI)` | Object Inherit — applies to files in the directory |
| `(CI)` | Container Inherit — applies to subdirectories |
| `R` | Read-only access |

### Alternative: Run the Agent as a different account

If the customer doesn't want to modify ACLs, they can change the Agent service to run under a domain account that already has access to the SQL Server log directory. This is done in `Services.msc` → Datadog Agent → Properties → Log On.

### What to tell the customer

> "The Datadog Agent runs as `ddagentuser` by default on Windows. SQL Server's Log directory is typically locked down to the SQL Server service account. You need to grant `ddagentuser` read access to the Log folder using `icacls`, or run the Agent under an account that already has access."

---

## 4. Step 3: Fix the Agent Log Config YAML

Customers sometimes have incorrect YAML keys or extra fields in their log configuration. Here's a real example of a broken config and the corrected version.

### Broken config (real customer example)

```yaml
logs: 
  - type: "file"
    path: "E:\\Program Files\\Microsoft SQL Server\\MSSQL14.MSSQLSERVER\\MSSQL\\Log\\ERRORL*"
    encoding: "utf-16-le"
    service: "SqlServer"
    source: "sqlserver"
    tags: ["env:QA"]
    log_processing_rules: 
      - Type: "multi_line"
        Name: "new_log_start_with_date"
        replace_placeholder: ""
        Pattern: "\\d{4}\\-\\d{2}\\-\\d{2}"
        Regex: "^\\d{4}\\-\\d{2}\\-\\d{2}"
        Placeholder: null
```

### Issues found

| Problem | What's Wrong | Fix |
|---|---|---|
| **Capitalized keys** | `Type`, `Name`, `Pattern` | Datadog Agent YAML keys are **lowercase**: `type`, `name`, `pattern` |
| **Extra fields** | `Regex`, `Placeholder`, `replace_placeholder` | These are not valid fields for `multi_line` rules — remove them |
| **Glob pattern** | `ERRORL*` | Works, but `ERRORLOG*` is more explicit and standard |

### Corrected config

```yaml
logs:
  - type: file
    path: "E:\\Program Files\\Microsoft SQL Server\\MSSQL14.MSSQLSERVER\\MSSQL\\Log\\ERRORLOG*"
    encoding: utf-16-le
    service: sqlserver
    source: sqlserver
    tags:
      - "env:QA"
    log_processing_rules:
      - type: multi_line
        name: new_log_start_with_date
        pattern: '^\d{4}-\d{2}-\d{2}'
```

### Config file location on Windows

The log config goes inside the SQL Server integration config:

```
C:\ProgramData\Datadog\conf.d\sqlserver.d\conf.yaml
```

It sits alongside the `instances` block:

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
      - 'env:QA'

logs:
  - type: file
    path: "E:\\Program Files\\Microsoft SQL Server\\MSSQL14.MSSQLSERVER\\MSSQL\\Log\\ERRORLOG*"
    encoding: utf-16-le
    service: sqlserver
    source: sqlserver
    tags:
      - "env:QA"
    log_processing_rules:
      - type: multi_line
        name: new_log_start_with_date
        pattern: '^\d{4}-\d{2}-\d{2}'
```

### `log_processing_rules` field reference for `multi_line`

The `multi_line` type only accepts these three fields:

| Field | Required | Description |
|---|---|---|
| `type` | Yes | Must be `multi_line` |
| `name` | Yes | A unique name for the rule |
| `pattern` | Yes | Regex that matches the **start** of a new log entry. Lines not matching this pattern are appended to the previous entry. |

The pattern `^\d{4}-\d{2}-\d{2}` matches SQL Server error log entries that start with a date like `2025-02-12`, which is the standard format.

### Why `encoding: utf-16-le` matters

SQL Server error logs on Windows are encoded in **UTF-16 LE** (Little Endian). Without this setting, the Agent will read garbled characters. Always include `encoding: utf-16-le` for SQL Server error logs on Windows.

### What to tell the customer

> "The log processing rules need lowercase YAML keys (`type`, `name`, `pattern`) — the Agent won't recognize capitalized versions. For multi-line aggregation, you only need those three fields. Remove any extra fields like `Regex`, `Placeholder`, or `replace_placeholder`. Also make sure `encoding: utf-16-le` is set, since SQL Server writes error logs in UTF-16 on Windows."

---

## 5. Step 4: Enable Log Collection in the Agent

Log collection is **disabled by default** in the Datadog Agent. The customer must enable it in the main Agent config.

### Enable in `datadog.yaml`

**File:** `C:\ProgramData\Datadog\datadog.yaml`

```yaml
logs_enabled: true
```

### Verify it's enabled

```powershell
& "C:\Program Files\Datadog\Datadog Agent\bin\agent.exe" status
```

Look for the **Logs Agent** section:

```
==========
Logs Agent
==========
    Logs: [Enabled]
```

If it says `[Disabled]`, the `logs_enabled: true` setting is missing or the Agent hasn't been restarted.

### What to tell the customer

> "Make sure `logs_enabled: true` is set in your main `datadog.yaml` file (not the integration config). Log collection is off by default. After adding this, restart the Agent."

---

## 6. Step 5: Restart and Validate

### Restart the Agent

**Windows (PowerShell as Administrator):**

```powershell
Restart-Service -Name datadogagent
```

Or via the Datadog Agent Manager tray icon.

### Check log collection status

```powershell
& "C:\Program Files\Datadog\Datadog Agent\bin\agent.exe" status
```

Look for the **Logs Agent** section. A healthy output:

```
==========
Logs Agent
==========
    Logs: [Enabled]

  sqlserver
  ---------
    Type: file
    Path: E:\Program Files\Microsoft SQL Server\MSSQL14.MSSQLSERVER\MSSQL\Log\ERRORLOG*
    Status: OK
    Inputs: ERRORLOG, ERRORLOG.1
```

### If you still see the error

Run the Agent's `configcheck` to validate the YAML:

```powershell
& "C:\Program Files\Datadog\Datadog Agent\bin\agent.exe" configcheck
```

Check the Agent logs for detailed errors:

```
C:\ProgramData\Datadog\logs\agent.log
```

### Verify in the Datadog UI

1. Go to **Logs** in the Datadog UI
2. Filter by `source:sqlserver`
3. Logs should start appearing within 1-2 minutes

---

## 7. Common Mistakes and Fixes

| Mistake | Symptom | Fix |
|---|---|---|
| Wrong path (drive, version, or instance name) | `could not find any file matching pattern` | Run `SELECT SERVERPROPERTY('ErrorLogFileName')` and correct the path |
| Agent service account lacks read access | `could not find any file matching pattern` / `check that all its subdirectories are executable` | Grant `ddagentuser` read access with `icacls` |
| Capitalized YAML keys (`Type`, `Name`, `Pattern`) | `log_processing_rules` silently ignored; logs are single-line instead of multi-line | Use lowercase: `type`, `name`, `pattern` |
| Extra fields in `log_processing_rules` | Possible YAML parse errors or ignored rules | Remove `Regex`, `Placeholder`, `replace_placeholder` — only use `type`, `name`, `pattern` |
| Missing `encoding: utf-16-le` | Logs appear as garbled/unreadable characters | Add `encoding: utf-16-le` to the log config |
| `logs_enabled` not set in `datadog.yaml` | Logs Agent shows `[Disabled]` in agent status | Add `logs_enabled: true` to `C:\ProgramData\Datadog\datadog.yaml` |
| Using forward slashes in Windows paths | Path not found | Use double backslashes (`\\`) in YAML strings, or use single-quoted strings with single backslashes |
| Glob pattern too narrow (`ERRORL*`) | May miss files if naming changes | Use `ERRORLOG*` for clarity |

---

## 8. Reference: SQL Server Version to Instance Path

The directory name under `Microsoft SQL Server\` changes with each SQL Server version:

| SQL Server Version | Directory Name | Default Full Path |
|---|---|---|
| SQL Server 2012 | `MSSQL11.MSSQLSERVER` | `C:\Program Files\Microsoft SQL Server\MSSQL11.MSSQLSERVER\MSSQL\Log\` |
| SQL Server 2014 | `MSSQL12.MSSQLSERVER` | `C:\Program Files\Microsoft SQL Server\MSSQL12.MSSQLSERVER\MSSQL\Log\` |
| SQL Server 2016 | `MSSQL13.MSSQLSERVER` | `C:\Program Files\Microsoft SQL Server\MSSQL13.MSSQLSERVER\MSSQL\Log\` |
| SQL Server 2017 | `MSSQL14.MSSQLSERVER` | `C:\Program Files\Microsoft SQL Server\MSSQL14.MSSQLSERVER\MSSQL\Log\` |
| SQL Server 2019 | `MSSQL15.MSSQLSERVER` | `C:\Program Files\Microsoft SQL Server\MSSQL15.MSSQLSERVER\MSSQL\Log\` |
| SQL Server 2022 | `MSSQL16.MSSQLSERVER` | `C:\Program Files\Microsoft SQL Server\MSSQL16.MSSQLSERVER\MSSQL\Log\` |

> **Note:** `MSSQLSERVER` is the default instance name. Named instances replace this with the instance name (e.g., `MSSQL14.SQLPROD`). Always verify with `SERVERPROPERTY('ErrorLogFileName')`.

---

## Summary: Checklist for the Customer

| Step | Action | Command / Location |
|---|---|---|
| **1. Find the real path** | Query SQL Server for the error log location | `SELECT SERVERPROPERTY('ErrorLogFileName')` |
| **2. Fix permissions** | Grant the Agent service account read access to the Log directory | `icacls "<path>\Log" /grant ddagentuser:(OI)(CI)R` |
| **3. Fix the YAML** | Use lowercase keys, remove extra fields, set correct path and encoding | `C:\ProgramData\Datadog\conf.d\sqlserver.d\conf.yaml` |
| **4. Enable logs** | Set `logs_enabled: true` in the main Agent config | `C:\ProgramData\Datadog\datadog.yaml` |
| **5. Restart & validate** | Restart the Agent and check status | `Restart-Service -Name datadogagent` then `agent.exe status` |

> **Official Docs:** [SQL Server Integration — Log Collection](https://docs.datadoghq.com/integrations/sqlserver/?tab=host#log-collection)
