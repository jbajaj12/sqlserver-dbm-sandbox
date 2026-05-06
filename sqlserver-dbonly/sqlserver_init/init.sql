CREATE LOGIN datadog WITH PASSWORD = 'Password2!';
GO
CREATE USER datadog FOR LOGIN datadog;
GO
GRANT CONNECT ANY DATABASE to datadog;
GO 


GRANT CONNECT ANY DATABASE to datadog;
GO
GRANT VIEW SERVER STATE to datadog;
GO
GRANT VIEW ANY DEFINITION to datadog;
GO
--GRANT VIEW SERVER PERFORMANCE STATE to datadog;
--GO
-- If not using either of Log Shipping Monitoring (available in Agent v7.50+) or
-- SQL Server Agent Monitoring (available in Agent v7.57+), comment out the next three lines:
--USE msdb;
--CREATE USER datadog FOR LOGIN datadog;
--GRANT SELECT to datadog;

-- Create database if it doesn't exist
IF NOT EXISTS (SELECT * FROM sys.databases WHERE name = 'MyDatabase')
BEGIN
    CREATE DATABASE MyDatabase;
END
GO

USE MyDatabase;
GO

-- Step 1: Create the Employees table
CREATE TABLE Employees (
    EmployeeID INT PRIMARY KEY,
    FirstName NVARCHAR(50),
    LastName NVARCHAR(50),
    HireDate DATE
);
GO

-- Step 2: Insert sample data into the Employees table
INSERT INTO Employees (EmployeeID, FirstName, LastName, HireDate)
VALUES (1, 'John', 'Doe', '2020-01-01'),
       (2, 'Jane', 'Smith', '2021-05-15'),
       (3, 'Alice', 'Johnson', '2019-07-10');
GO

-- Step 3: Create the stored procedure
CREATE PROCEDURE GetTopEmployee
AS
BEGIN
    -- Ensure at least one row is returned
    SELECT TOP 1 *
    FROM Employees
    ORDER BY EmployeeID; -- Adjust to a valid column for sorting
END;
GO

-- Grant execute permission on the stored procedure
GRANT EXECUTE ON GetTopEmployee TO datadog;
GO

-- Create tables for query generator
CREATE TABLE users (
    id INT IDENTITY(1,1) PRIMARY KEY,
    name NVARCHAR(100),
    email NVARCHAR(255),
    created_at DATETIME,
    updated_at DATETIME,
    status NVARCHAR(20)
);

CREATE TABLE orders (
    id INT IDENTITY(1,1) PRIMARY KEY,
    name NVARCHAR(100),
    email NVARCHAR(255),
    created_at DATETIME,
    updated_at DATETIME,
    status NVARCHAR(20),
    price DECIMAL(10,2),
    quantity INT
);

CREATE TABLE products (
    id INT IDENTITY(1,1) PRIMARY KEY,
    name NVARCHAR(100),
    email NVARCHAR(255),
    created_at DATETIME,
    updated_at DATETIME,
    status NVARCHAR(20),
    price DECIMAL(10,2),
    quantity INT
);

CREATE TABLE categories (
    id INT IDENTITY(1,1) PRIMARY KEY,
    name NVARCHAR(100),
    email NVARCHAR(255),
    created_at DATETIME,
    updated_at DATETIME,
    status NVARCHAR(20)
);

-- Insert some initial data
SET IDENTITY_INSERT users ON;
INSERT INTO users (id, name, email, created_at, updated_at, status)
VALUES 
    (1, 'John Doe', 'john@example.com', GETDATE(), GETDATE(), 'active'),
    (2, 'Jane Smith', 'jane@example.com', GETDATE(), GETDATE(), 'active');
SET IDENTITY_INSERT users OFF;

SET IDENTITY_INSERT orders ON;
INSERT INTO orders (id, name, email, created_at, updated_at, status, price, quantity)
VALUES 
    (1, 'Order 1', 'order1@example.com', GETDATE(), GETDATE(), 'pending', 99.99, 1),
    (2, 'Order 2', 'order2@example.com', GETDATE(), GETDATE(), 'completed', 149.99, 2);
SET IDENTITY_INSERT orders OFF;

SET IDENTITY_INSERT products ON;
INSERT INTO products (id, name, email, created_at, updated_at, status, price, quantity)
VALUES 
    (1, 'Product 1', 'product1@example.com', GETDATE(), GETDATE(), 'active', 29.99, 10),
    (2, 'Product 2', 'product2@example.com', GETDATE(), GETDATE(), 'active', 49.99, 5);
SET IDENTITY_INSERT products OFF;

SET IDENTITY_INSERT categories ON;
INSERT INTO categories (id, name, email, created_at, updated_at, status)
VALUES 
    (1, 'Category 1', 'category1@example.com', GETDATE(), GETDATE(), 'active'),
    (2, 'Category 2', 'category2@example.com', GETDATE(), GETDATE(), 'active');
SET IDENTITY_INSERT categories OFF;