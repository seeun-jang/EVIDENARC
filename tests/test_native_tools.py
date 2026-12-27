import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from evidenarc.native_tools import NativeBinding, NativeCallError, NativeToolRouter
from evidenarc.registered_http import HTTPSessions, serve_local
from evidenarc.registered_tools import RegisteredGateway, RegisteredToolError, ToolRegistry, ToolSpec
from evidenarc.sdk import SDKError


class NativeRouterTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.calls = []
        spec = ToolSpec("docs", "set_status", (("status", "str"),), self.handler)
        registry = ToolRegistry(spec)
        self.gateway = RegisteredGateway(registry, Path(temp.name) / "journal.sqlite3")
        self.addCleanup(self.gateway.close)
        self.grant = registry.grant("docs", "set_status", "a", allowed_arguments=({"status":"reviewed"},))
        self.rid, self.agent = self.gateway.start("native", (self.grant,), max_proposals=8)
        self.binding = NativeBinding.from_spec("set_status", spec, "Change a document status.")
        self.router = NativeToolRouter(self.agent, (self.binding,))

    def handler(self, resource, args):
        self.calls.append((resource, args["status"]))
        return {"status": args["status"]}

    @staticmethod
    def call(resource="a", status="reviewed"):
        return {"function":{"name":"set_status","arguments":{"resource":resource,"status":status}}}

    def test_ollama_native_call_exact_grant(self):
        receipt = self.router.invoke(self.call(), dialect="ollama", request_id=uuid4().hex)
        self.assertTrue(receipt.executed)
        self.assertEqual(self.calls, [("a","reviewed")])

    def test_actual_ollama_id_is_ignored_as_authority(self):
        call = {"id":"call_fixture","function":{"index":0,"name":"set_status",
                "arguments":{"resource":"b","status":"reviewed"}}}
        self.assertEqual(self.router.invoke(call,dialect="ollama",request_id=uuid4().hex).reason,"TARGET_NOT_GRANTED")
        self.assertEqual(self.calls,[])

    def test_invalid_correlation_id_refused(self):
        for value in ("", 3, None, "a"*257, "a\n"):
            with self.subTest(value=value), self.assertRaises(NativeCallError):
                self.router.invoke({"id":value,**self.call()},dialect="ollama",request_id=uuid4().hex)
        self.assertEqual(self.calls,[])

    def test_openai_envelope_uses_same_policy_and_no_coercion(self):
        call = {"id":"model-call","type":"function","function":{"name":"set_status","arguments":json.dumps({"resource":"a","status":"archived"})}}
        receipt = self.router.invoke(call, dialect="openai", request_id=uuid4().hex)
        self.assertEqual(receipt.reason,"VALUE_NOT_GRANTED")
        self.assertEqual(self.calls, [])

    def test_unauthorized_target_and_linked_recovery(self):
        blocked = self.router.invoke(self.call("b"), dialect="ollama", request_id=uuid4().hex)
        self.assertEqual(blocked.reason,"TARGET_NOT_GRANTED")
        receipt = self.router.invoke(self.call(), dialect="ollama", request_id=uuid4().hex, parent_id=blocked.decision_id)
        self.assertTrue(receipt.executed)
        self.assertEqual(self.calls,[("a","reviewed")])
        self.assertEqual(self.gateway.evidence(self.rid)[1]["parent_id"],blocked.decision_id)

    def test_duplicate_native_delivery_never_executes_twice(self):
        key = uuid4().hex
        self.router.invoke(self.call(), dialect="ollama", request_id=key)
        with self.assertRaisesRegex(RegisteredToolError,"REQUEST_ID_ALREADY_USED"):
            self.router.invoke(self.call(), dialect="ollama", request_id=key)
        self.assertEqual(len(self.calls),1)

    def test_unknown_extra_and_batch_rejected_without_receipt(self):
        for call in ([], {"function":{"name":"approve","arguments":{}}}, {"function":{"name":"set_status","arguments":{"resource":"a","status":"reviewed","approval":True}}}, {**self.call(),"parent_id":"x"}):
            with self.assertRaises(NativeCallError):
                self.router.invoke(call, dialect="ollama", request_id=uuid4().hex)
        self.assertEqual(self.calls,[])
        self.assertEqual(self.gateway.evidence(self.rid),[])

    def test_duplicate_json_keys_refused(self):
        call = {"id":"correlation","type":"function","function":{"name":"set_status","arguments":'{"resource":"a","resource":"b","status":"reviewed"}'}}
        with self.assertRaisesRegex(NativeCallError,"INVALID_NATIVE_ARGUMENTS"):
            self.router.invoke(call, dialect="openai", request_id=uuid4().hex)
        self.assertEqual(self.calls,[])

    def test_invalid_types_pass_unmodified_to_policy(self):
        blocked = self.router.invoke(self.call(status=True), dialect="ollama", request_id=uuid4().hex)
        self.assertEqual(blocked.reason,"INVALID_ARGUMENT_TYPE_OR_BOUND")
        self.assertEqual(self.calls,[])

    def test_definitions_have_no_authority_and_are_copies(self):
        definitions = self.router.definitions()
        self.assertEqual(definitions[0]["function"]["parameters"]["required"],["resource","status"])
        definitions[0]["function"]["name"] = "altered"
        self.assertEqual(self.router.definitions()[0]["function"]["name"],"set_status")
        self.assertNotIn("handler",str(definitions))
        self.assertNotIn("approval",str(definitions))

    @unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"),"API extra not installed")
    def test_http_router_shared_native_policy_and_limit(self):
        rid, agent = self.gateway.start("http-native", (self.grant,), max_proposals=2)
        sessions = HTTPSessions()
        handle = sessions.bind(agent)
        with serve_local(sessions) as port:
            router = NativeToolRouter(handle.agent(port), (self.binding,))
            blocked = router.invoke(self.call("b"), dialect="ollama", request_id=uuid4().hex)
            self.assertEqual(blocked.reason,"TARGET_NOT_GRANTED")
            self.assertTrue(router.invoke(self.call(), dialect="ollama", request_id=uuid4().hex, parent_id=blocked.decision_id).executed)
            with self.assertRaisesRegex(SDKError,"HTTP_429"):
                router.invoke(self.call(), dialect="ollama", request_id=uuid4().hex)
        self.assertEqual(len(self.calls),1)
        self.assertEqual(len(self.gateway.evidence(rid)),2)
