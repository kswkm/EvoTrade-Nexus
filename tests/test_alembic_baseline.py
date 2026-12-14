import pytest

from app.db.base import Base
from app.db.init_db import init_db
import app.db.models  # noqa: F401 — import registers all mappings


def test_all_current_models_are_registered_in_shared_metadata():
    assert set(Base.metadata.tables) == {
        "accounts",
        "asset_identifiers",
        "asset_ticker_history",
        "assets",
        "experiments",
        "asset_features",
        "feature_definitions",
        "feature_run_inputs",
        "feature_runs",
        "feature_run_fundamental_inputs",
        "fundamental_collection_run_items",
        "fundamental_collection_attempts",
        "fundamental_collection_attempt_events",
        "fundamental_collection_runs",
        "fundamental_collection_run_observations",
        "fundamental_collection_run_payloads",
        "fundamental_entities",
        "fundamental_entity_assets",
        "fundamental_observations",
        "fundamental_observation_lineage",
        "fundamental_observation_payloads",
        "fundamental_payload_manifests",
        "fundamental_payload_objects",
        "market_bars",
        "orders",
        "positions",
        "strategy_decisions",
        "strategy_versions",
        "trade_records",
    }


def test_legacy_initializer_cannot_create_schema():
    with pytest.raises(RuntimeError, match="schema creation is disabled"):
        init_db()
