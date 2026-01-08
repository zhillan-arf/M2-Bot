-- Migration: Create unified user system for cross-platform identity
-- This allows linking Discord and Telegram accounts to share tasks, logs, and balances

-- Main users table - stores unified user IDs
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Platform mappings - links platform-specific IDs to unified user IDs
CREATE TABLE IF NOT EXISTS user_platforms (
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    platform TEXT NOT NULL,  -- 'discord' or 'telegram'
    platform_user_id TEXT NOT NULL,
    linked_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    PRIMARY KEY (platform, platform_user_id)
);

-- Link codes for cross-platform account linking
CREATE TABLE IF NOT EXISTS user_link_codes (
    code TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    used BOOLEAN DEFAULT FALSE
);

-- Index for faster lookups
CREATE INDEX IF NOT EXISTS idx_user_platforms_user_id ON user_platforms(user_id);
CREATE INDEX IF NOT EXISTS idx_user_link_codes_user_id ON user_link_codes(user_id);
CREATE INDEX IF NOT EXISTS idx_user_link_codes_expires ON user_link_codes(expires_at) WHERE NOT used;

