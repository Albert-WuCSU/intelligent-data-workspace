"""D086 question-first (QF-UI/QF-ROUTE): no preselected metric/source, discovery
scope binding, intent routing and the consulting terminal without SQL.

Fake gateway and synthetic MCP only; no real model, no company data."""
import asyncio
import json
import threading
import time
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from data_workspace.auth import PublicError
from data_workspace.config import Settings
from data_workspace.main import create_app
from data_workspace.model_budget import EstimatedBudget
from data_workspace.model_provider import MessagesProvider, ModelConfiguration
from data_workspace.semantic_contracts import PublishInput, SemanticDraftInput
from data_workspace.semantic_metadata import read_schema
from data_workspace.semantic_store import SemanticStore
from data_workspace.sdk_agent_backend import SdkBudget, WebGovernedBackend
from data_workspace.sdk_agent_runner import SdkRunnerConfig
from test_agent import AUTH, H, BASE, fixture, metric
from test_sdk_agent import FIXTURE_TOKEN, FakeGateway

SDK_MODEL = "deepseek-v4.1-flash"
AI_PLAN_ENDPOINT = "http://ada-cli-golang.ctripcorp.com/coding-plan/v1/messages"


def build_app(tmp_path, gateway_port, publish=True):
    app = create_app(Settings(
        mode="development",
        dev_identity=True,
        sdk_web_agent=True,
        sdk_web_test_base_url=f"http://127.0.0.1:{gateway_port}",
    ))
    store, database = fixture(tmp_path)
    app.state.sources = store
    app.state.semantics = SemanticStore(tmp_path / "semantics")
    published = None
    source_id = str(uuid4())
    if publish:
        with store.db() as db:
            db.execute(
                "INSERT INTO profiles(id,owner,name,version,enabled,database_path,source_label,last_test_at) VALUES(?,?,?,?,?,?,?,?)",
                [source_id, store.owner(AUTH), "question-first fixture", 1, 1, str(database), "independent fixture", "2026-11-06"],
            )
        body = SemanticDraftInput(
            domain="orders", name="Totals", owner_note="fixture only",
            source_id=source_id, table_id="t0", grain=["id"], grain_note="per record",
            metrics=[metric()],
        )
        draft = app.state.semantics.draft(AUTH, body)
        schema = asyncio.run(read_schema(store, AUTH, source_id, "t0"))
        published = app.state.semantics.publish(
            AUTH,
            PublishInput(draft_id=draft.draft_id, validation_id=str(uuid4()), request_id=str(uuid4()), approve_definition=True),
            draft,
            schema,
        )

    def model_response(request):
        return httpx.Response(200, json={
            "type": "message", "role": "assistant", "model": SDK_MODEL,
            "stop_reason": "end_turn", "content": [{"type": "text", "text": "{}"}],
            "usage": {"input_tokens": 1, "output_tokens": 1},
        })
    app.state.model_provider = MessagesProvider(
        ModelConfiguration(AI_PLAN_ENDPOINT, SDK_MODEL, "anthropic_messages", "bearer"),
        FIXTURE_TOKEN,
        EstimatedBudget(tmp_path / "budget"),
        httpx.MockTransport(model_response),
    )
    app.state.model_provider._verified = True
    app.state.model_enabled = True
    app.state.model_preset = "ai_plan"
    model_ref = f"{app.state.model_tests.generation}:{app.state.model_provider.configuration.version}"
    return app, source_id, published, model_ref


def question_first_body(model_ref, question="What is total amount?"):
    return {
        "request_id": str(uuid4()),
        "question": question,
        "model_ref": model_ref,
        "accept_model_egress": True,
    }


def wait_task(client, task_id, phase=None, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/agent/tasks/{task_id}")
        assert response.status_code == 200, response.text
        task = response.json()
        if phase is not None:
            if task["phase"] == phase:
                return task
        elif task["phase"] not in ("PLANNING", "VALIDATING", "EXECUTING", "CHECKING"):
            return task
        time.sleep(0.1)
    raise AssertionError(f"task {task_id} did not reach {phase or 'terminal'}; phase={task['phase']}; code={task.get('error_code')}")


@pytest.fixture
def gateway():
    server = FakeGateway()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(10)


def test_question_first_request_contract_pairing():
    from data_workspace.agent_contracts import AgentRequest
    base = {"request_id": str(uuid4()), "question": "q", "model_ref": "m", "accept_model_egress": True}
    AgentRequest(**base)
    AgentRequest(**base, semantic_version_id=str(uuid4()), selected_source_refs=[str(uuid4())])
    with pytest.raises(ValueError):
        # a preselected semantic without its source scope is rejected
        AgentRequest(**base, semantic_version_id=str(uuid4()), selected_source_refs=[])
    with pytest.raises(ValueError):
        # source refs without a semantic have no meaning in the question-first flow
        AgentRequest(**base, selected_source_refs=[str(uuid4())])


def test_legacy_engine_rejects_question_first_before_any_model_call(tmp_path):
    from data_workspace.agent_contracts import AgentRequest
    app, _source_id, _published, _model_ref = build_app(tmp_path, gateway_port=1, publish=False)
    legacy = app.state.agent.legacy
    body = AgentRequest(**question_first_body("any:ref"))
    with pytest.raises(PublicError) as exc:
        asyncio.run(legacy.start(AUTH, body))
    assert exc.value.code == "AGENT_SEMANTIC_REQUIRED"
    assert not legacy.tasks


def test_question_first_data_query_binds_scope_and_succeeds(tmp_path, gateway):
    app, source_id, published, model_ref = build_app(tmp_path, gateway.server_port)
    with TestClient(app, base_url=BASE, client=("127.0.0.1", 1)) as client:
        response = client.post("/api/v1/agent/tasks", json=question_first_body(model_ref), headers=H)
        assert response.status_code == 200, response.text
        task = response.json()
        assert task["phase"] == "PLANNING"
        assert task["semantic_version_id"] is None
        task_id = task["id"]
        waiting = wait_task(client, task_id, "AWAITING_CONFIRMATION")
        # The model's proposal bound the task to the one authorized semantic.
        assert waiting["semantic_version_id"] == published.id
        assert waiting["plan"]["metric"]["id"] == "total"
        assert waiting["query_path"] == "L1"
        record = app.state.agent.sdk.records[task_id]
        assert record.bound is True and record.scope and record.scope[0]["semantic_version_id"] == published.id
        assert record.s1_bundle is not None
        landed = client.post(
            f"/api/v1/agent/tasks/{task_id}/confirm",
            json={"plan_hash": waiting["plan_hash"], "execution_generation": waiting["execution_generation"], "confirm_execute": True},
            headers=H,
        )
        assert landed.status_code == 200, landed.text
        result = wait_task(client, task_id, "SUCCEEDED")
        assert result["result"]["rows"] == [[11325]]
        assert result["sql_executed"] is True
        assert result["intent"] == "data_query"
        assert result["semantic_version_id"] == published.id
        assert result["consultation"] is None
        assert not gateway.errors and gateway.auth_ok and not gateway.rows_leaked


def test_question_first_consulting_ends_consulted_without_sql(tmp_path, gateway):
    gateway.consult = True
    app, source_id, published, model_ref = build_app(tmp_path, gateway.server_port)
    with TestClient(app, base_url=BASE, client=("127.0.0.1", 1)) as client:
        response = client.post("/api/v1/agent/tasks", json=question_first_body(model_ref, question="解释一下已发布口径，暂不取数"), headers=H)
        assert response.status_code == 200, response.text
        task_id = response.json()["id"]
        result = wait_task(client, task_id, "CONSULTED")
        assert result["sql_executed"] is False
        assert result["result"] is None
        assert result["plan"] is None
        assert result["intent"] == "consulting"
        assert result["answer"] and "咨询" in result["answer"]
        consultation = result["consultation"]
        assert consultation["sql_executed"] is False
        assert consultation["semantic_versions"] == [
            {"semantic_version_id": published.id, "semantic_state_revision": published.state_revision}
        ]
        assert consultation["receipt_id"].startswith("consult-")
        assert any("finish_consultation" in d["tools"] for d in result["dialogue"])
        assert not any("execute_approved_query" in d["tools"] for d in result["dialogue"])
        assert not gateway.errors


def test_question_first_empty_catalog_consults_with_next_step(tmp_path, gateway):
    gateway.consult = True
    app, _source_id, _published, model_ref = build_app(tmp_path, gateway.server_port, publish=False)
    with TestClient(app, base_url=BASE, client=("127.0.0.1", 1)) as client:
        response = client.post("/api/v1/agent/tasks", json=question_first_body(model_ref, question="有哪些可用指标？"), headers=H)
        assert response.status_code == 200, response.text
        task_id = response.json()["id"]
        result = wait_task(client, task_id, "CONSULTED")
        assert result["consultation"]["semantic_versions"] == []
        assert result["intent"] == "consulting"
        assert result["sql_executed"] is False
        record = app.state.agent.sdk.records[task_id]
        assert record.scope == []
        assert not gateway.errors


def test_consultation_scope_version_mismatch_is_rejected(tmp_path, gateway):
    app, source_id, published, model_ref = build_app(tmp_path, gateway.server_port)
    with TestClient(app, base_url=BASE, client=("127.0.0.1", 1)) as client:
        response = client.post("/api/v1/agent/tasks", json=question_first_body(model_ref), headers=H)
        assert response.status_code == 200, response.text
        task_id = response.json()["id"]
        service = app.state.agent.sdk
        record = service.records[task_id]
        # A tampered consultation receipt citing a version outside the frozen
        # scope must fail the task instead of publishing a fake consultation.
        tampered = {
            "status": "CONSULTED",
            "consultation": {
                "intent": "consulting", "route_receipt": "route-x", "receipt_id": "consult-x",
                "binding_hash": record.binding_hash, "sql_executed": False,
                "semantic_versions": [{"semantic_version_id": str(uuid4()), "semantic_state_revision": 0}],
            },
            "binding_hash": record.binding_hash,
            "model_ref": record.task.model_ref,
            "model_config_version": record.config_version,
            "model_text": "tampered",
            "usage": {SDK_MODEL: {"inputTokens": 10, "outputTokens": 5}},
            "backend_events": [],
        }
        service._finish(record, {"result": tampered})
        assert record.task.phase == "FAILED"
        assert record.task.error_code == "SDK_CONSULT_RECEIPT_INVALID"
        record.cancel_event.set()


def test_discovery_backend_catalog_search_bind_and_bridge_gates(tmp_path):
    from data_workspace.warehouse.aggregate_contract import AggregateRequest, schema_hash
    from data_workspace.warehouse.local_file import LocalFileWarehouse
    store, database = fixture(tmp_path / "a")
    store2, database2 = fixture(tmp_path / "b")
    description = LocalFileWarehouse(database).describe("t0")
    entry_a = {
        "semantic_version_id": str(uuid4()), "semantic_state_revision": 3,
        "semantic_fingerprint": "a" * 64, "semantic_name": "Totals A", "semantic_version": 1,
        "source_id": str(uuid4()), "source_version": 1,
        "warehouse_schema_hash": schema_hash(description),
        "database": database, "table": "t0",
        "metrics": [metric()], "grain": ["id"], "time_meaning": None,
    }
    entry_b = {
        "semantic_version_id": str(uuid4()), "semantic_state_revision": 1,
        "semantic_fingerprint": "b" * 64, "semantic_name": "Totals B", "semantic_version": 1,
        "source_id": str(uuid4()), "source_version": 1,
        "warehouse_schema_hash": schema_hash(LocalFileWarehouse(database2).describe("t0")),
        "database": database2, "table": "t0",
        "metrics": [metric()], "grain": ["id"], "time_meaning": None,
    }
    backend = WebGovernedBackend(
        database, table="t0", metrics=[metric()], grain=["id"], time_meaning=None,
        warehouse_schema_hash=entry_a["warehouse_schema_hash"], skill_sha256="s" * 64,
        budget=SdkBudget(), confirmation_path=tmp_path / "confirm.json",
        binding_hash="c" * 64, idempotency_key=str(uuid4()),
        confirmation_timeout_seconds=10, state_writer=None,
        catalog=[entry_a, entry_b], preselected=False,
    )
    backend.record_skill("governed:data-query", "s" * 64)
    # Discovery search covers both authorized entries and lists the catalog.
    route = backend.search_semantics("What is total amount?")
    assert route["published_metric_match"] is True
    assert {c["semantic_version_id"] for c in route["candidates"]} == {entry_a["semantic_version_id"], entry_b["semantic_version_id"]}
    assert len(route["catalog_metrics"]) == 2 and route["scope"] == "authorized_published_semantics"
    # Advanced bridges stay denied until a metric binds the task.
    with pytest.raises(PublicError, match="SDK_SCOPE_UNBOUND"):
        asyncio.run(backend.propose_query_batch({}))
    with pytest.raises(PublicError, match="SDK_SCOPE_UNBOUND"):
        asyncio.run(backend.list_existing_artifacts())
    # A proposal binds exactly one entry and builds a governed plan.
    proposal = backend.propose_metric_query(route["route_receipt"], "total", [], None, [])
    assert proposal["plan_hash"]
    assert backend.bound_semantic_version_id == entry_a["semantic_version_id"]
    assert backend.database == database
    # Consulting after a plan exists is a conflict, not a silent switch.
    with pytest.raises(PublicError, match="SDK_CONSULT_PLAN_CONFLICT"):
        backend.finish_consultation(route["route_receipt"])


def test_finish_consultation_requires_skill_route_and_valid_intent(tmp_path):
    store, database = fixture(tmp_path)
    from data_workspace.warehouse.aggregate_contract import schema_hash
    from data_workspace.warehouse.local_file import LocalFileWarehouse
    backend = WebGovernedBackend(
        database, table="t0", metrics=[metric()], grain=["id"], time_meaning=None,
        warehouse_schema_hash=schema_hash(LocalFileWarehouse(database).describe("t0")),
        skill_sha256="s" * 64, budget=SdkBudget(),
        confirmation_path=tmp_path / "confirm.json", binding_hash="c" * 64,
        idempotency_key=str(uuid4()), confirmation_timeout_seconds=10,
        state_writer=None, preselected=True,
    )
    with pytest.raises(PublicError, match="SDK_SKILL_REQUIRED"):
        backend.finish_consultation("route-x")
    backend.record_skill("governed:data-query", "s" * 64)
    with pytest.raises(PublicError, match="SDK_ROUTE_DENIED"):
        backend.finish_consultation("route-x")
    route = backend.search_semantics("What is total amount?")
    with pytest.raises(PublicError, match="SDK_CONSULT_INTENT_INVALID"):
        backend.finish_consultation(route["route_receipt"], intent="data_query")
    receipt = backend.finish_consultation(route["route_receipt"], intent="analysis")
    assert receipt["status"] == "CONSULTED" and receipt["sql_executed"] is False
    assert backend.consultation["intent"] == "analysis"
    assert backend.consultation["consulted_metrics"] == ["total"]


def test_runner_config_scope_gates(tmp_path, monkeypatch):
    monkeypatch.setenv("SDK_RUNNER_MINIMAL", "1")
    monkeypatch.setenv("SDK_RUNNER_JOB", "1")
    monkeypatch.setenv("SDK_WEB_TEST", "1")
    monkeypatch.setenv("SDK_WEB_AUTH_TOKEN", "x" * 32)
    database = fixture(tmp_path)[1]
    scope_entry = {
        "semantic_version_id": str(uuid4()), "semantic_state_revision": 2,
        "semantic_fingerprint": "a" * 64, "semantic_name": "Totals", "semantic_version": 1,
        "source_id": str(uuid4()), "source_version": 1,
        "warehouse_schema_hash": "b" * 64, "database": str(database), "table": "t0",
        "metrics": [metric().model_dump(mode="json")], "grain": ["id"], "time_meaning": None,
    }
    def scope_config(**overrides):
        value = {
            "database": "", "question": "What is total amount?",
            "base_url": "http://127.0.0.1:9999", "runtime_root": str(tmp_path / "runtime"),
            "task_id": str(uuid4()), "model": SDK_MODEL, "mode": "web_catalog",
            "auto_confirm_fixture": False, "wall_clock_seconds": 300,
            "model_ref": "generation:configversion", "model_config_version": "abcdef1234567890",
            "binding_hash": "c" * 64, "idempotency_key": str(uuid4()),
            "confirmation_timeout_seconds": 600, "test_gateway": True,
            "question_first": True,
            "scope": [scope_entry],
        }
        value.update(overrides)
        return SdkRunnerConfig.from_dict(value)
    scope_config().validate()
    # An empty authorized catalog is legal only for an explicit question-first task.
    scope_config(scope=[]).validate()
    with pytest.raises(PublicError, match="SDK_SCOPE_MODE_DENIED"):
        scope_config(question_first=False).validate()
    with pytest.raises(PublicError, match="SDK_SCOPE_INVALID"):
        bad = json.loads(json.dumps(scope_entry)); bad["semantic_state_revision"] = "two"
        scope_config(scope=[bad]).validate()
    with pytest.raises(PublicError, match="SDK_SCOPE_INVALID"):
        bad = json.loads(json.dumps(scope_entry)); bad["unexpected"] = 1
        scope_config(scope=[bad]).validate()
    with pytest.raises(PublicError, match="SDK_SCOPE_INVALID"):
        scope_config(scope=[scope_entry] * 9).validate()
    with pytest.raises(PublicError, match="SDK_FIXTURE_NOT_FOUND"):
        # no scope and no database cannot run
        SdkRunnerConfig.from_dict({
            "database": "", "question": "q", "base_url": "http://127.0.0.1:9999",
            "runtime_root": str(tmp_path / "runtime"), "task_id": str(uuid4()),
            "model": SDK_MODEL, "mode": "web_catalog", "auto_confirm_fixture": False,
            "wall_clock_seconds": 300, "model_ref": "g:c", "model_config_version": "abcdef1234567890",
            "semantic_version_id": str(uuid4()), "source_id": str(uuid4()),
            "semantic_fingerprint": "a" * 64, "warehouse_schema_hash": "b" * 64,
            "binding_hash": "c" * 64, "idempotency_key": str(uuid4()),
            "metrics": [metric().model_dump(mode="json")], "grain": ["id"],
            "confirmation_timeout_seconds": 600, "test_gateway": True,
        }).validate()
