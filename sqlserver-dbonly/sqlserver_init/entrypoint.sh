#!/bin/bash
echo "ENTRYPOINT SCRIPT"

# Start SQL Server in the background
/opt/mssql/bin/sqlservr &

# Wait for SQL Server to start up (max 30s)
echo "Waiting for SQL Server to start..."
sleep 20

# Run the initialization script
echo "Running init script..."
/opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P 'Password1!' -i /init.sql -C

# Keep container running
wait