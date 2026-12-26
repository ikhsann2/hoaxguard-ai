"""Row Level Security dan indeks vektor (hanya PostgreSQL)."""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

OWNED = [
    "user_profiles", "subscriptions", "usage_limits", "usage_logs", "submitted_news", "analysis_history", "extracted_claims",
    "research_sources", "verification_evidence", "image_analysis", "payments", "complaints",
]
INTERNAL = ["auth_tokens", "payment_webhooks", "admin_settings", "model_evaluations", "audit_logs", "api_usage"]
SERVICE = "current_setting('app.role', true) = 'service'"
OWNER = "{col} = nullif(current_setting('app.user_id', true), '')"


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    rules = [(t, f"{SERVICE} or {OWNER.format(col='user_id')}") for t in OWNED]
    rules += [("users", f"{SERVICE} or {OWNER.format(col='id')}")]
    rules += [(t, SERVICE) for t in INTERNAL]
    for table, rule in rules:
        op.execute(f"alter table {table} enable row level security")
        op.execute(f"alter table {table} force row level security")
        op.execute(f"create policy hg_access on {table} using ({rule}) with check ({rule})")
    op.execute("create index ix_sources_embedding on research_sources using hnsw (embedding vector_cosine_ops)")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("drop index if exists ix_sources_embedding")
    for table in OWNED + INTERNAL + ["users"]:
        op.execute(f"drop policy if exists hg_access on {table}")
        op.execute(f"alter table {table} no force row level security")
        op.execute(f"alter table {table} disable row level security")
