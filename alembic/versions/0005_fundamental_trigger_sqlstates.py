"""Give fundamental validation triggers integrity SQLSTATEs.

Existing 0004 trigger definitions raise PL/pgSQL's generic P0001 code. These
trigger checks represent data integrity rules, so expose them as check
violations and identify their logical constraint in PostgreSQL diagnostics.
"""

import re

from alembic import op
import sqlalchemy as sa


revision = "0005_fundamental_sqlstates"
down_revision = "0004_fundamental_data"
branch_labels = None
depends_on = None


TRIGGER_FUNCTIONS = {
    "validate_fundamental_entity_asset": ("ck_fundamental_entity_assets_trigger_integrity", 2),
    "validate_fundamental_collection_item": ("ck_fundamental_collection_run_items_trigger_integrity", 1),
    "validate_fundamental_observation": ("ck_fundamental_observations_trigger_integrity", 7),
    "validate_feature_fundamental_input": ("ck_feature_run_fundamental_inputs_trigger_integrity", 5),
    "prevent_fundamental_history_mutation": ("ck_fundamental_history_append_only", 1),
}

RAISE_PATTERN = re.compile(r"RAISE EXCEPTION\s+('(?:[^']|'')*')", re.IGNORECASE)
ASSIGNED_RAISE_PATTERN = re.compile(
    r"RAISE EXCEPTION USING ERRCODE = '23514', CONSTRAINT = '[^']+', MESSAGE = ('(?:[^']|'')*')",
    re.IGNORECASE,
)


def _function_definition(name: str) -> str:
    definition = op.get_bind().execute(
        sa.text(
            "SELECT pg_get_functiondef(p.oid) "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'public' AND p.proname = :name AND p.pronargs = 0"
        ),
        {"name": name},
    ).scalar_one_or_none()
    if definition is None:
        raise RuntimeError(f"Expected 0004 trigger function is missing: {name}")
    return definition


def upgrade() -> None:
    for name, (constraint_name, expected_count) in TRIGGER_FUNCTIONS.items():
        definition = _function_definition(name)

        def assign_integrity_state(match: re.Match[str]) -> str:
            return (
                "RAISE EXCEPTION USING ERRCODE = '23514', "
                f"CONSTRAINT = '{constraint_name}', MESSAGE = {match.group(1)}"
            )

        updated, count = RAISE_PATTERN.subn(assign_integrity_state, definition)
        if count != expected_count:
            raise RuntimeError(
                f"Unexpected RAISE EXCEPTION count for {name}: expected {expected_count}, got {count}"
            )
        op.execute(updated)


def downgrade() -> None:
    for name, (_constraint_name, expected_count) in TRIGGER_FUNCTIONS.items():
        definition = _function_definition(name)
        updated, count = ASSIGNED_RAISE_PATTERN.subn(r"RAISE EXCEPTION \1", definition)
        if count != expected_count:
            raise RuntimeError(
                f"Unexpected integrity RAISE count for {name}: expected {expected_count}, got {count}"
            )
        op.execute(updated)
