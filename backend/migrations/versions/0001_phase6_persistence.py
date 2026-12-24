"""Frozen Phase 6 relational schema; independent of future ORM model changes."""
from alembic import op

revision = "0001_phase6"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute('\nCREATE TABLE incidents (\n\tid VARCHAR(36) NOT NULL, \n\ttitle VARCHAR(120) NOT NULL, \n\tscenario VARCHAR(40) NOT NULL, \n\tstatus VARCHAR(32) NOT NULL, \n\tprovider VARCHAR(64) NOT NULL, \n\tmode VARCHAR(32) NOT NULL, \n\tplan_version INTEGER NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tstate_json JSON NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n')
    op.execute('CREATE INDEX ix_incidents_scenario ON incidents (scenario)')
    op.execute('CREATE INDEX ix_incidents_status ON incidents (status)')
    op.execute('\nCREATE TABLE verified_episodes (\n\tid SERIAL NOT NULL, \n\tincident_id VARCHAR(36) NOT NULL, \n\tscenario VARCHAR(40) NOT NULL, \n\tfacts_json JSON NOT NULL, \n\tverified_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (incident_id)\n)\n\n')
    op.execute('CREATE INDEX ix_verified_episodes_scenario ON verified_episodes (scenario)')
    op.execute('\nCREATE TABLE agent_executions (\n\tid SERIAL NOT NULL, \n\tincident_id VARCHAR(36) NOT NULL, \n\tsequence INTEGER NOT NULL, \n\tagent VARCHAR(40) NOT NULL, \n\tstatus VARCHAR(32) NOT NULL, \n\tmessage TEXT NOT NULL, \n\tattempt INTEGER NOT NULL, \n\tplan_version INTEGER NOT NULL, \n\toccurred_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_agent_execution_sequence UNIQUE (incident_id, sequence), \n\tFOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE\n)\n\n')
    op.execute('CREATE INDEX ix_agent_executions_incident_id ON agent_executions (incident_id)')
    op.execute('\nCREATE TABLE approval_decisions (\n\tid SERIAL NOT NULL, \n\tincident_id VARCHAR(36) NOT NULL, \n\tplan_version INTEGER NOT NULL, \n\tapproved BOOLEAN NOT NULL, \n\tcomment VARCHAR(500) NOT NULL, \n\tdecided_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE\n)\n\n')
    op.execute('CREATE INDEX ix_approval_decisions_incident_id ON approval_decisions (incident_id)')
    op.execute('\nCREATE TABLE audit_events (\n\tid SERIAL NOT NULL, \n\tincident_id VARCHAR(36) NOT NULL, \n\tevent_key VARCHAR(100) NOT NULL, \n\tevent_type VARCHAR(60) NOT NULL, \n\tpayload_json JSON NOT NULL, \n\toccurred_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_audit_event_key UNIQUE (incident_id, event_key), \n\tFOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE\n)\n\n')
    op.execute('CREATE INDEX ix_audit_events_incident_id ON audit_events (incident_id)')
    op.execute('CREATE INDEX ix_audit_events_incident_id_id ON audit_events (incident_id, id)')
    op.execute('CREATE INDEX ix_audit_events_occurred_at ON audit_events (occurred_at)')
    op.execute('\nCREATE TABLE infrastructure_metric_snapshots (\n\tid SERIAL NOT NULL, \n\tincident_id VARCHAR(36) NOT NULL, \n\tmetrics_json JSON NOT NULL, \n\tsimulated BOOLEAN NOT NULL, \n\tsampled_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE\n)\n\n')
    op.execute('CREATE INDEX ix_infrastructure_metric_snapshots_incident_id ON infrastructure_metric_snapshots (incident_id)')
    op.execute('CREATE INDEX ix_infrastructure_metric_snapshots_sampled_at ON infrastructure_metric_snapshots (sampled_at)')
    op.execute('\nCREATE TABLE provider_token_usage (\n\tid SERIAL NOT NULL, \n\tincident_id VARCHAR(36) NOT NULL, \n\tprovider VARCHAR(64) NOT NULL, \n\tusage_json JSON NOT NULL, \n\trecorded_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE\n)\n\n')
    op.execute('CREATE INDEX ix_provider_token_usage_incident_id ON provider_token_usage (incident_id)')
    op.execute('\nCREATE TABLE remediation_plans (\n\tid SERIAL NOT NULL, \n\tincident_id VARCHAR(36) NOT NULL, \n\tplan_version INTEGER NOT NULL, \n\tplan_json JSON NOT NULL, \n\trationale TEXT NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_remediation_plan_version UNIQUE (incident_id, plan_version), \n\tFOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE\n)\n\n')
    op.execute('CREATE INDEX ix_remediation_plans_incident_id ON remediation_plans (incident_id)')
    op.execute('\nCREATE TABLE tool_executions (\n\tid SERIAL NOT NULL, \n\tincident_id VARCHAR(36) NOT NULL, \n\ttool VARCHAR(80) NOT NULL, \n\tagent VARCHAR(40) NOT NULL, \n\tstatus VARCHAR(32) NOT NULL, \n\tplan_version INTEGER NOT NULL, \n\targuments_json JSON NOT NULL, \n\tresult_json JSON, \n\toccurred_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE\n)\n\n')
    op.execute('CREATE INDEX ix_tool_executions_incident_id ON tool_executions (incident_id)')
    op.execute('\nCREATE TABLE workflow_executions (\n\tincident_id VARCHAR(36) NOT NULL, \n\tthread_id VARCHAR(120) NOT NULL, \n\tcheckpoint_backend VARCHAR(32) NOT NULL, \n\tstate VARCHAR(32) NOT NULL, \n\tlast_checkpoint_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tinterrupted BOOLEAN NOT NULL, \n\tPRIMARY KEY (incident_id), \n\tFOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE\n)\n\n')
    op.execute('CREATE INDEX ix_workflow_executions_thread_id ON workflow_executions (thread_id)')


def downgrade():
    op.drop_table('workflow_executions')
    op.drop_table('tool_executions')
    op.drop_table('remediation_plans')
    op.drop_table('provider_token_usage')
    op.drop_table('infrastructure_metric_snapshots')
    op.drop_table('audit_events')
    op.drop_table('approval_decisions')
    op.drop_table('agent_executions')
    op.drop_table('verified_episodes')
    op.drop_table('incidents')
