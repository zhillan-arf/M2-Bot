-- Migration: Add user_id column to tasks table
-- Run this in your Supabase SQL editor

-- Add user_id column to tasks table
ALTER TABLE tasks ADD COLUMN IF NOT EXISTS user_id TEXT;

-- Create index for better query performance
CREATE INDEX IF NOT EXISTS idx_tasks_user_id ON tasks(user_id);

-- Note: Existing tasks will have NULL user_id. You may want to update them manually if needed.

