"""Trusted workflow ordering must be enforced at runtime, not in a prompt."""
import tempfile
import unittest
from pathlib import Path
from evidenarc.registered_tools import ToolRegistry, ToolSpec, RegisteredGateway
from evidenarc.registered_http import HTTPSessions, serve_local
import importlib.util


class PrerequisiteTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.calls=[]
        def read(r,a):
            self.calls.append("read")
            return {"resource":r}
        def write(r,a):
            self.calls.append("write")
            return {"status":a["status"]}
        self.registry=ToolRegistry(ToolSpec("docs","read",(),read),
            ToolSpec("docs","write",(("status","str"),),write))
        self.gateway=RegisteredGateway(self.registry,Path(temp.name)/"journal.sqlite3")
        self.addCleanup(self.gateway.close)
        self.read=self.registry.grant("docs","read","a")
        self.write=self.registry.grant("docs","write","a",allowed_arguments=({"status":"reviewed"},))
        self.read_action={"tool":"docs","operation":"read","resource":"a","arguments":{}}
        self.write_action={"tool":"docs","operation":"write","resource":"a","arguments":{"status":"reviewed"}}

    def start(self):
        return self.gateway.start("ordered",(self.read,self.write),prerequisites=((self.read,self.write),))

    def test_write_before_read_is_blocked_then_allowed(self):
        rid,agent=self.start()
        self.assertEqual(agent.submit(self.write_action).reason,"PREREQUISITE_NOT_EXECUTED")
        self.assertEqual(self.calls,[])
        self.assertTrue(agent.submit(self.read_action).executed)
        self.assertTrue(agent.submit(self.write_action).executed)
        self.assertEqual(self.calls,["read","write"])
        self.assertEqual(self.gateway._db.execute("SELECT COUNT(*) FROM registered_prerequisites WHERE run_id=?",(rid,)).fetchone()[0],1)

    def test_denied_read_and_other_run_do_not_satisfy_order(self):
        _,other=self.start()
        other.submit(self.read_action)
        _,agent=self.start()
        agent.submit({**self.read_action,"resource":"b"})
        self.assertEqual(agent.submit(self.write_action).reason,"PREREQUISITE_NOT_EXECUTED")
        self.assertEqual(self.calls,["read"])

    def test_cycles_duplicate_edges_and_outside_grants_refused(self):
        outside=self.registry.grant("docs","read","b")
        for edges in (((self.read,self.read),),((self.read,self.write),(self.write,self.read)),
                      ((self.read,self.write),(self.read,self.write)),((outside,self.write),)):
            with self.subTest(edges=edges),self.assertRaisesRegex(ValueError,"INVALID_PREREQUISITES"):
                self.gateway.start("bad",(self.read,self.write),prerequisites=edges)

    def test_unrelated_missing_grant_keeps_existing_reason(self):
        _,agent=self.start()
        self.assertEqual(agent.submit({**self.write_action,"resource":"b"}).reason,"TARGET_NOT_GRANTED")
        self.assertEqual(self.calls,[])

    @unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"),"API extra not installed")
    def test_http_cannot_bypass_order(self):
        rid,agent=self.start()
        sessions=HTTPSessions()
        handle=sessions.bind(agent)
        with serve_local(sessions) as port:
            client=handle.agent(port)
            blocked=client.submit(self.write_action)
            self.assertEqual(blocked.reason,"PREREQUISITE_NOT_EXECUTED")
            self.assertTrue(client.replan(blocked.decision_id,self.read_action).executed)
            self.assertTrue(client.submit(self.write_action).executed)
        self.assertEqual(self.calls,["read","write"])
