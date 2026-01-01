"""Initial schema with jobs and kiosk_events tables

Revision ID: 001_initial
Revises: 
Create Date: 2025-01-01 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create job state enum
    job_state_enum = postgresql.ENUM(
        'CREATED', 'READY', 'AWAIT_CONFIRMATION', 'PRINTING', 
        'COMPLETED', 'FAILED', 'EXPIRED',
        name='jobstate',
        create_type=True
    )
    job_state_enum.create(op.get_bind())
    
    # Create jobs table
    op.create_table(
        'jobs',
        sa.Column('job_id', sa.String(36), primary_key=True),
        sa.Column('pickup_code', sa.String(6), nullable=False, unique=True),
        sa.Column('state', job_state_enum, nullable=False, server_default='CREATED'),
        sa.Column('file_url', sa.String(512), nullable=False),
        sa.Column('preview_url', sa.String(512), nullable=True),
        sa.Column('file_sha256', sa.String(64), nullable=True),
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=True),
        sa.Column('page_count', sa.Integer(), nullable=False),
        sa.Column('filename', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('kiosk_id', sa.String(64), nullable=True),
        sa.Column('error_code', sa.String(64), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('upload_channel', sa.String(32), server_default='whatsapp', nullable=False),
    )
    
    # Create indexes
    op.create_index('ix_jobs_pickup_code', 'jobs', ['pickup_code'])
    op.create_index('ix_jobs_state', 'jobs', ['state'])
    op.create_index('ix_jobs_expires_at', 'jobs', ['expires_at'])
    op.create_index('ix_jobs_kiosk_id', 'jobs', ['kiosk_id'])
    
    # Create kiosk_events table
    op.create_table(
        'kiosk_events',
        sa.Column('event_id', sa.String(36), primary_key=True),
        sa.Column('kiosk_id', sa.String(64), nullable=False),
        sa.Column('job_id', sa.String(36), nullable=True),
        sa.Column('event_type', sa.String(64), nullable=False),
        sa.Column('payload_json', postgresql.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('message', sa.Text(), nullable=True),
    )
    
    # Create indexes
    op.create_index('ix_kiosk_events_kiosk_id', 'kiosk_events', ['kiosk_id'])
    op.create_index('ix_kiosk_events_job_id', 'kiosk_events', ['job_id'])
    op.create_index('ix_kiosk_events_event_type', 'kiosk_events', ['event_type'])
    op.create_index('ix_kiosk_events_created_at', 'kiosk_events', ['created_at'])


def downgrade() -> None:
    op.drop_index('ix_kiosk_events_created_at', 'kiosk_events')
    op.drop_index('ix_kiosk_events_event_type', 'kiosk_events')
    op.drop_index('ix_kiosk_events_job_id', 'kiosk_events')
    op.drop_index('ix_kiosk_events_kiosk_id', 'kiosk_events')
    op.drop_table('kiosk_events')
    
    op.drop_index('ix_jobs_kiosk_id', 'jobs')
    op.drop_index('ix_jobs_expires_at', 'jobs')
    op.drop_index('ix_jobs_state', 'jobs')
    op.drop_index('ix_jobs_pickup_code', 'jobs')
    op.drop_table('jobs')
    
    # Drop enum type
    op.execute('DROP TYPE jobstate')

