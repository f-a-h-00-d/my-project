/* =============================================================
   Olist E-commerce Data Model - Database setup (SQL Server)
   Run once in SSMS / Azure Data Studio before loading the data.
   ============================================================= */

IF DB_ID('olist') IS NULL
    CREATE DATABASE olist;
GO

USE olist;
GO

-- Landing zone for the untouched CSV data (loaded by python/load_raw.py)
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'raw')
    EXEC('CREATE SCHEMA raw');
GO

-- Schema for the cleaned staging layer (built by the dbt part of the team)
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'staging')
    EXEC('CREATE SCHEMA staging');
GO
