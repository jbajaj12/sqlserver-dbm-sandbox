# SQL Server Query Generator

This Python application generates and executes random SQL queries on SQL Server databases. It's designed to work with the existing SQL Server setup in the `sqlserver-dbonly` folder.

## Features

- Generates random queries of different types (SELECT, INSERT, UPDATE, DELETE)
- Works with both SQL Server instances (ssql and ssql-2)
- Uses realistic data types (strings, numbers, dates, status values)
- Configurable query parameters
- Proper error handling and logging
- Automatic connection management

## Configuration

The `config.yaml` file contains two main sections:

1. `databases`: Connection settings for SQL Server instances
   - host (ssql or ssql-2)
   - port (1433)
   - database (master)
   - user (sa)
   - password (Password1!)
   - enabled (true/false)

2. `query_generation`: Parameters for query generation
   - num_queries: Number of queries to generate
   - query_types: Types of queries to generate (SELECT, INSERT, UPDATE, DELETE)
   - table_names: List of table names to use
   - column_names: List of column names to use

## Usage

The query generator is automatically started when you run:
```bash
docker-compose up
```

To view the query generator logs:
```bash
docker-compose logs -f query-generator
```

## Notes

- The script uses the Faker library to generate realistic-looking data
- All operations are logged for debugging purposes
- Failed queries are logged but don't stop the execution
- The service will automatically restart on failure
- The configuration can be modified by editing the config.yaml file 