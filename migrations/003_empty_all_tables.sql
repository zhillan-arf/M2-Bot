-- Migration: Empty all tables for Discord Assistant Bot
-- Run this in your Supabase SQL editor
-- WARNING: This will permanently remove all data from these tables.

TRUNCATE TABLE
    tasks,
    logs,
    observations,
    transactions;


