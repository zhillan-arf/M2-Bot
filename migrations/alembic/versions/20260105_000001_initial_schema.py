"""Initial schema - creates all tables for M2 bot.

Revision ID: 001
Revises: 
Create Date: 2026-01-05 00:00:01

This migration combines all the original SQL migrations into a single
initial schema for clean deployments.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create users table - for unified cross-platform identity
    op.create_table(
        'users',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create user_platforms table - links platform IDs to unified user IDs
    op.create_table(
        'user_platforms',
        sa.Column('user_id', sa.Text(), nullable=False),
        sa.Column('platform', sa.Text(), nullable=False),
        sa.Column('platform_user_id', sa.Text(), nullable=False),
        sa.Column('linked_at', sa.DateTime(timezone=True), server_default=sa.text('NOW()'), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('platform', 'platform_user_id')
    )
    op.create_index('idx_user_platforms_user_id', 'user_platforms', ['user_id'])
    
    # Create user_link_codes table - for cross-platform account linking
    op.create_table(
        'user_link_codes',
        sa.Column('code', sa.Text(), nullable=False),
        sa.Column('user_id', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('used', sa.Boolean(), server_default=sa.text('FALSE'), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('code')
    )
    op.create_index('idx_user_link_codes_user_id', 'user_link_codes', ['user_id'])
    op.create_index(
        'idx_user_link_codes_expires', 
        'user_link_codes', 
        ['expires_at'],
        postgresql_where=sa.text('NOT used')
    )
    
    # Create tasks table
    op.create_table(
        'tasks',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('date_created', sa.DateTime(timezone=True), server_default=sa.text('NOW()'), nullable=False),
        sa.Column('date_deadline', sa.Date(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('type', sa.Text(), nullable=False),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('user_id', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('NOW()'), nullable=False),
        sa.CheckConstraint("type IN ('personal', 'company')", name='tasks_type_check'),
        sa.CheckConstraint("status IN ('wip', 'completed', 'dropped')", name='tasks_status_check'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_tasks_date_deadline', 'tasks', ['date_deadline'])
    op.create_index('idx_tasks_status', 'tasks', ['status'])
    op.create_index('idx_tasks_user_id', 'tasks', ['user_id'])
    
    # Create logs table
    op.create_table(
        'logs',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('NOW()'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_logs_date', 'logs', ['date'])
    
    # Create observations table
    op.create_table(
        'observations',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('date_created', sa.Date(), nullable=False),
        sa.Column('type', sa.Text(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('NOW()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('NOW()'), nullable=False),
        sa.CheckConstraint("type IN ('person', 'place', 'concept')", name='observations_type_check'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_observations_type', 'observations', ['type'])
    op.create_index('idx_observations_name', 'observations', ['name'])
    
    # Create transactions table
    op.create_table(
        'transactions',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('date_created', sa.Date(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('type', sa.Text(), nullable=False),
        sa.Column('amount', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('NOW()'), nullable=False),
        sa.CheckConstraint("type IN ('income', 'expenditure')", name='transactions_type_check'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_transactions_date_created', 'transactions', ['date_created'])
    op.create_index('idx_transactions_type', 'transactions', ['type'])


def downgrade() -> None:
    # Drop tables in reverse order of creation (respecting foreign keys)
    op.drop_table('transactions')
    op.drop_table('observations')
    op.drop_table('logs')
    op.drop_table('tasks')
    op.drop_table('user_link_codes')
    op.drop_table('user_platforms')
    op.drop_table('users')

