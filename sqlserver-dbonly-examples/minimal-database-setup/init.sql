IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = 'MyDatabase')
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
