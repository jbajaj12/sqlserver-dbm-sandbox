# Fix SQL Server Error Log Collection (Minimal)

> **Customer environment:** Windows Server 2016 Datacenter

The Agent reports: `could not find any file matching pattern ... check that all its subdirectories are executable`

---

## 1. Get the real error log path

```sql
SELECT SERVERPROPERTY('ErrorLogFileName') AS ErrorLogPath;
```

Use whatever path this returns. Replace the path in the Agent config accordingly.

---

## 2. Grant the Agent read access to the Log directory

```powershell
# Check what account the Agent runs as (usually ddagentuser)
Get-WmiObject Win32_Service -Filter "Name='datadogagent'" | Select-Object StartName

# Grant read access (replace the path with the real one from step 1)
icacls "E:\Program Files\Microsoft SQL Server\MSSQL14.MSSQLSERVER\MSSQL\Log" /grant ddagentuser:(OI)(CI)R
```

---

## 3. Fix the log config

**File:** `C:\ProgramData\Datadog\conf.d\sqlserver.d\conf.yaml`

Add a `logs:` block (replace the path with the real one from step 1):

```yaml
logs:
  - type: file
    path: "E:\\Program Files\\Microsoft SQL Server\\MSSQL14.MSSQLSERVER\\MSSQL\\Log\\ERRORLOG*"
    encoding: utf-16-le
    service: sqlserver
    source: sqlserver
    log_processing_rules:
      - type: multi_line
        name: new_log_start_with_date
        pattern: '^\d{4}-\d{2}-\d{2}'
```

Key things that break this if wrong:
- `encoding: utf-16-le` is required -- SQL Server writes logs in UTF-16 on Windows
- YAML keys must be **lowercase** (`type`, `name`, `pattern` -- not `Type`, `Name`, `Pattern`)
- Only `type`, `name`, and `pattern` are valid fields under `log_processing_rules` for `multi_line`

---

## 4. Enable log collection

**File:** `C:\ProgramData\Datadog\datadog.yaml`

```yaml
logs_enabled: true
```

This is off by default. Without it, the `logs:` block in the integration config is ignored.

---

## 5. Restart and check

```powershell
Restart-Service -Name datadogagent
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
```

In the output, look for the **Logs Agent** section:

```
Logs Agent
==========
    Logs: [Enabled]

  sqlserver
  ---------
    Type: file
    Path: E:\Program Files\Microsoft SQL Server\MSSQL14.MSSQLSERVER\MSSQL\Log\ERRORLOG*
    Status: OK
```

If you still see the error, check `C:\ProgramData\Datadog\logs\agent.log` for details.
