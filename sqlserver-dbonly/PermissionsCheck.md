# Verify permissions — run on SQL Server instance

The `datadog` user needs these server-level permissions for DBM. They may already be granted -- check first:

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

---

## Apply and validate

**1. Edit the config file** at `C:\ProgramData\Datadog\conf.d\sqlserver.d\conf.yaml`

**2. Restart the Agent (PowerShell as Administrator):**

```powershell
Restart-Service -Name datadogagent
```

**3. Check status:**

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
```

Look for these lines in the `sqlserver` section -- non-zero counts mean DBM is active:

```
Database Monitoring Activity Samples: Last Run: 1, Total: 169
Database Monitoring Metadata Samples: Last Run: 1, Total: 6
Database Monitoring Query Metrics: Last Run: 1, Total: 27
Database Monitoring Query Samples: Last Run: 5, Total: 43
```
