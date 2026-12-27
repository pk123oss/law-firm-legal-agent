"""Run from backend with python -m unittest discover -s tests."""
import json
import unittest
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import main
from app.config import settings
from app.database import Base, get_db
from app.models import AgentExecutionLog, ConsultationMessage, ConsultationSession, User
from app.rag.vector_store import LegalKnowledgeBase
from app.routers import client, model
from app.auth import get_current_user


class ExplorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        directory = stack.enter_context(TemporaryDirectory(ignore_cleanup_errors=True))
        stack.enter_context(patch.object(settings, "CHROMA_DIR", Path(directory)))
        kb = LegalKnowledgeBase()
        kb.ingest_from_kb_dir()
        stack.enter_context(patch.object(client, "kb_instance", kb))
        stack.enter_context(patch.object(model, "kb_instance", kb))
        cls.api = TestClient(main.app)  # No lifespan: do not initialise the application's database.
        cls.addClassCleanup(cls.api.close)

    def setUp(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        factory = sessionmaker(bind=engine)
        self.db = factory()
        self.addCleanup(self.db.close)
        self.enterContext(patch.object(client, "SessionLocal", factory))
        self.enterContext(patch.dict(main.app.dependency_overrides, {
            get_db: lambda: self.db,
            get_current_user: lambda: User(id=1, role="client"),
        }))
        self.enterContext(patch.object(httpx, "AsyncClient",
                                      partial(httpx.AsyncClient, transport=httpx.MockTransport(self.ollama))))
        self.offline = False
        self.truncated = False

    def ollama(self, req):
        if self.offline:
            raise httpx.ConnectError("offline")
        if req.url.path == "/api/show":
            return httpx.Response(200, json={"model_info": {"general.architecture": "qwen2",
                                  "qwen2.block_count": 28}, "system": "private"})
        data = json.loads(req.content)
        self.assertEqual(data["options"]["num_ctx"], 4096)
        stats = {"done": True, "prompt_eval_count": 22, "eval_count": 3,
                 "eval_duration": 200000000, "context": [1, 2]}
        if data["stream"]:
            tail = "" if self.truncated else json.dumps(stats)
            return httpx.Response(200, text='{"message":{"content":"测试"}}\n' + tail)
        return httpx.Response(200, json={**stats, "message": {"content": '{"clauses":[]}'}})

    def events(self, route, **body):
        res = self.api.post("/api/client/" + route, json=body)
        self.assertEqual(res.status_code, 200)
        return [json.loads(line[6:]) for line in res.text.splitlines() if line.startswith("data: ")]

    def test_private_overview(self):
        res = self.api.get("/api/model/overview").json()
        self.assertEqual(res["metadata"]["layers"], 28)
        self.assertNotIn("private", json.dumps(res))
        self.assertGreater(res["chunks"], 0)
        self.offline = True
        self.assertIsNone(self.api.get("/api/model/overview").json()["metadata"])
        del main.app.dependency_overrides[get_current_user]
        self.assertEqual(self.api.get("/api/model/overview").status_code, 401)
        self.assertEqual(self.api.post("/api/client/consult/preview", json={"question": "测试"}).status_code, 401)
        self.assertEqual(self.api.post("/api/model/forward", json={"text": "测试"}).status_code, 401)

    def test_forward_stream_and_limits(self):
        post = lambda text: self.api.post("/api/model/forward", json={"text": text})
        self.assertEqual(post(" ").status_code, 400)
        self.assertEqual(post("a" * 161).status_code, 422)
        with patch("app.services.forward_pass.load_tokenizer") as tokenizer:
            tokenizer.return_value.encode.return_value.ids = list(range(33))
            self.assertIn('33 个 Token', post('输入').text)
        packets = [{"type": "tokens"}, {"type": "layer"}, {"type": "done"}]
        with patch("app.services.forward_pass.forward", return_value=iter(packets)):
            res = post("双方约定")
        self.assertEqual(res.headers["cache-control"], "no-store")
        self.assertEqual([json.loads(line[6:]) for line in res.text.splitlines() if line], packets)
        self.assertEqual(self.db.query(ConsultationSession).count(), 0)

    def test_preview_does_not_save(self):
        refs, delta, done = self.events("consult/preview", question="劳动合同试用期", session_id=999)
        self.assertIsNone(refs["session_id"])
        self.assertEqual(len(refs["trace"]["vector"]), 384)
        self.assertEqual(len(refs["cited_articles"]), 3)
        self.assertEqual(delta["content"], "测试")
        self.assertEqual(done["metrics"]["eval_count"], 3)
        self.assertNotIn("context", done["metrics"])
        for table in [ConsultationSession, ConsultationMessage, AgentExecutionLog]:
            self.assertEqual(self.db.query(table).count(), 0)

    def test_consult_and_document(self):
        refs, _, done = self.events("consult/stream", question="劳动合同")
        self.assertEqual(done["status"], "success")
        self.assertEqual(self.db.query(ConsultationMessage).count(), 2)
        more = self.events("consult/stream", question="试用期", session_id=refs["session_id"])
        self.assertEqual(more[0]["trace"]["history_messages"], 2)
        doc = self.events("documents/generate/stream", doc_type="文书", facts="测试")
        self.assertIn("id", doc[-1])
        self.assertEqual(doc[-1]["metrics"]["prompt_eval_count"], 22)

    def test_offline_fallback(self):
        self.offline = True
        for events in [self.events("consult/preview", question="试用期"),
                       self.events("documents/generate/stream", doc_type="文书", facts="测试")]:
            self.assertTrue(events[-2]["fallback"])
            self.assertNotEqual(events[-1]["status"], "success")
            self.assertEqual(events[-1]["metrics"], {})

    def test_interrupted_stream(self):
        self.truncated = True
        events = self.events("consult/preview", question="劳动合同")
        self.assertEqual(events[1]["content"], "测试")
        self.assertTrue(events[-2]["fallback"])
        self.assertNotIn("eval_count", events[-1]["metrics"])
        self.assertNotEqual(events[-1]["status"], "success")

    def test_contract_rule_fallback(self):
        self.offline = True
        rules = [{"trigger_patterns": ["演示标记"], "risk_name": "测试规则", "standard_suggestion": "样例"}]
        with patch("app.agents.contract_graph._load_risk_rules", return_value=rules):
            events = self.events("contracts/review/stream", title="演示", contract_text="这是用于触发离线测试分支的演示标记。")
        nodes = [ev for ev in events if "node" in ev]
        self.assertEqual(nodes[1]["log"]["rule_count"], 1)
        self.assertEqual(nodes[2]["node"], "generate_suggestions")
        self.assertEqual(nodes[2]["log"]["status"], "rule_only_fallback")
        self.assertEqual(nodes[2]["log"]["metrics"], {})
        self.assertTrue(events[-1]["result"]["report"]["suggestions"])

    def test_contract_actual_route(self):
        with patch("app.agents.contract_graph._load_risk_rules", return_value=[]):
            events = self.events("contracts/review/stream", title="演示", contract_text="双方协商约定交付时间和交付方式。")
        nodes = [ev for ev in events if "node" in ev]
        self.assertEqual([ev["node"] for ev in nodes], ["extract_clauses", "identify_risks", "compile_report"])
        self.assertEqual(nodes[1]["log"]["rule_count"], 0)
        self.assertEqual(nodes[0]["log"]["metrics"]["eval_count"], 3)
        self.assertNotIn("metrics", nodes[-1]["log"])
        self.assertIn("task_id", events[-1]["result"])
