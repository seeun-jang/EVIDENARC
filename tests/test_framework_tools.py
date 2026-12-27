import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from evidenarc.framework_tools import invoke_langchain_turn
from evidenarc.native_tools import NativeBinding, NativeCallError, NativeToolRouter
from evidenarc.registered_tools import RegisteredGateway, RegisteredToolError, ToolRegistry, ToolSpec


class FrameworkBridgeTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.effects=[]
        def read(resource,args):
            self.effects.append(resource)
            return {"resource":resource}
        spec=ToolSpec("docs","read",(),read)
        registry=ToolRegistry(spec)
        gateway=RegisteredGateway(registry,Path(self.temp.name)/"policy.sqlite3")
        self.addCleanup(gateway.close)
        _,agent=gateway.start("review",(registry.grant("docs","read","a"),))
        self.router=NativeToolRouter(agent,(NativeBinding.from_spec("read_document",spec,"Read document."),))

    def call(self, resource="a", **extra):
        return {"name":"read_document","args":{"resource":resource},"id":"provider-call","type":"tool_call",**extra}

    def invoke(self,calls,invalid=None,**kwargs):
        return invoke_langchain_turn(self.router,calls,invalid_calls=[] if invalid is None else invalid,
                                     request_id=kwargs.pop("request_id",uuid4().hex),**kwargs)

    def test_normal_result_and_actual_callback(self):
        result=self.invoke([self.call()])
        self.assertTrue(result.receipt.executed)
        self.assertEqual(self.effects,["a"])
        self.assertEqual(result.message_kwargs()["tool_call_id"],"provider-call")
        self.assertEqual(result.message_kwargs()["status"],"success")

    def test_block_then_recover_with_same_provider_id(self):
        denied=self.invoke([self.call("b")])
        self.assertEqual(denied.receipt.reason,"TARGET_NOT_GRANTED")
        self.assertEqual(denied.message_kwargs()["status"],"error")
        self.assertEqual(self.effects,[])
        allowed=self.invoke([self.call()],parent_id=denied.receipt.decision_id)
        self.assertTrue(allowed.receipt.executed)
        self.assertEqual(self.effects,["a"])

    def test_batch_and_invalid_calls_do_not_dispatch(self):
        for calls,invalid in (([self.call(),self.call("b")],[]),([self.call()],[{"error":"malformed"}]),([],[])):
            with self.subTest(calls=calls),self.assertRaises(NativeCallError):
                self.invoke(calls,invalid)
        self.assertEqual(self.effects,[])

    def test_extra_fields_null_id_and_invalid_type_rejected(self):
        for call in (self.call(id=None),self.call(type="tool_call_chunk"),self.call(authority="admin"),self.call(id="")):
            with self.subTest(call=call),self.assertRaises(NativeCallError):
                self.invoke([call])
        self.assertEqual(self.effects,[])

    def test_duplicate_host_delivery_id_cannot_execute_twice(self):
        request_id=uuid4().hex
        self.assertTrue(self.invoke([self.call()],request_id=request_id).receipt.executed)
        with self.assertRaisesRegex(RegisteredToolError,"REQUEST_ID_ALREADY_USED"):
            self.invoke([self.call(id="new-provider-id")],request_id=request_id)
        self.assertEqual(self.effects,["a"])
