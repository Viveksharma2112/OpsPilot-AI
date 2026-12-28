"""Phase 6 approval uniqueness, durable tool budgets, official checkpoint schema.

Checkpoint SQL is frozen from langgraph-checkpoint-postgres 3.x migrations 0-9.
Indexes are built transactionally for this local application (not CONCURRENTLY).
"""
import sqlalchemy as sa
from alembic import op

revision = "0002_phase6_acceptance"
down_revision = "0001_phase6"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    CREATE TABLE IF NOT EXISTS auth_users (
        id VARCHAR(32) PRIMARY KEY, username VARCHAR(40) UNIQUE NOT NULL,
        email VARCHAR(254) UNIQUE NOT NULL, full_name VARCHAR(120) NOT NULL,
        password_hash TEXT NOT NULL, role VARCHAR(20) NOT NULL DEFAULT 'Viewer',
        created_at TIMESTAMP WITH TIME ZONE NOT NULL, disabled BOOLEAN NOT NULL DEFAULT FALSE
    );
    CREATE TABLE IF NOT EXISTS refresh_tokens (
        token_hash VARCHAR(64) PRIMARY KEY, user_id VARCHAR(32) NOT NULL REFERENCES auth_users(id),
        expires_at BIGINT NOT NULL, revoked_at BIGINT, replaced_by VARCHAR(64)
    );
    CREATE TABLE IF NOT EXISTS auth_audit (
        id BIGSERIAL PRIMARY KEY, user_id VARCHAR(32), action VARCHAR(40) NOT NULL,
        target VARCHAR(120), metadata JSONB NOT NULL DEFAULT '{}', occurred_at TIMESTAMP WITH TIME ZONE NOT NULL
    );
    """)
    op.create_table("legacy_execution_reservations",
                    sa.Column("incident_id", sa.String(36), primary_key=True),
                    sa.Column("plan_version", sa.Integer(), primary_key=True))
    op.add_column("workflow_executions", sa.Column("tool_calls", sa.Integer(), nullable=False, server_default="0"))
    op.create_unique_constraint("uq_approval_plan_version", "approval_decisions", ["incident_id", "plan_version"])
    op.execute('CREATE TABLE IF NOT EXISTS checkpoint_migrations (\n    v INTEGER PRIMARY KEY\n);')
    op.execute("INSERT INTO checkpoint_migrations (v) VALUES (0) ON CONFLICT DO NOTHING")
    op.execute("CREATE TABLE IF NOT EXISTS checkpoints (\n    thread_id TEXT NOT NULL,\n    checkpoint_ns TEXT NOT NULL DEFAULT '',\n    checkpoint_id TEXT NOT NULL,\n    parent_checkpoint_id TEXT,\n    type TEXT,\n    checkpoint JSONB NOT NULL,\n    metadata JSONB NOT NULL DEFAULT '{}',\n    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)\n);")
    op.execute("INSERT INTO checkpoint_migrations (v) VALUES (1) ON CONFLICT DO NOTHING")
    op.execute("CREATE TABLE IF NOT EXISTS checkpoint_blobs (\n    thread_id TEXT NOT NULL,\n    checkpoint_ns TEXT NOT NULL DEFAULT '',\n    channel TEXT NOT NULL,\n    version TEXT NOT NULL,\n    type TEXT NOT NULL,\n    blob BYTEA,\n    PRIMARY KEY (thread_id, checkpoint_ns, channel, version)\n);")
    op.execute("INSERT INTO checkpoint_migrations (v) VALUES (2) ON CONFLICT DO NOTHING")
    op.execute("CREATE TABLE IF NOT EXISTS checkpoint_writes (\n    thread_id TEXT NOT NULL,\n    checkpoint_ns TEXT NOT NULL DEFAULT '',\n    checkpoint_id TEXT NOT NULL,\n    task_id TEXT NOT NULL,\n    idx INTEGER NOT NULL,\n    channel TEXT NOT NULL,\n    type TEXT,\n    blob BYTEA NOT NULL,\n    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)\n);")
    op.execute("INSERT INTO checkpoint_migrations (v) VALUES (3) ON CONFLICT DO NOTHING")
    op.execute('ALTER TABLE checkpoint_blobs ALTER COLUMN blob DROP not null;')
    op.execute("INSERT INTO checkpoint_migrations (v) VALUES (4) ON CONFLICT DO NOTHING")
    op.execute('SELECT 1;')
    op.execute("INSERT INTO checkpoint_migrations (v) VALUES (5) ON CONFLICT DO NOTHING")
    op.execute('\n    CREATE INDEX IF NOT EXISTS checkpoints_thread_id_idx ON checkpoints(thread_id);\n    ')
    op.execute("INSERT INTO checkpoint_migrations (v) VALUES (6) ON CONFLICT DO NOTHING")
    op.execute('\n    CREATE INDEX IF NOT EXISTS checkpoint_blobs_thread_id_idx ON checkpoint_blobs(thread_id);\n    ')
    op.execute("INSERT INTO checkpoint_migrations (v) VALUES (7) ON CONFLICT DO NOTHING")
    op.execute('\n    CREATE INDEX IF NOT EXISTS checkpoint_writes_thread_id_idx ON checkpoint_writes(thread_id);\n    ')
    op.execute("INSERT INTO checkpoint_migrations (v) VALUES (8) ON CONFLICT DO NOTHING")
    op.execute("ALTER TABLE checkpoint_writes ADD COLUMN IF NOT EXISTS task_path TEXT NOT NULL DEFAULT '';")
    op.execute("INSERT INTO checkpoint_migrations (v) VALUES (9) ON CONFLICT DO NOTHING")


def downgrade():
    op.drop_table("legacy_execution_reservations")
    # Checkpoints intentionally retained: schema rollback must not erase durable workflows.
    op.drop_constraint("uq_approval_plan_version", "approval_decisions", type_="unique")
    op.drop_column("workflow_executions", "tool_calls")
