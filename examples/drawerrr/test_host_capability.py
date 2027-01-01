"""Host-process bridge security tests, with independent synthetic inputs."""
import copy
import json
import os
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

import host_capability as bridge
import risk_delegation as d
from test_risk_delegation import payment, calendar, MODES


class HostCapabilityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.key = secrets.token_bytes(32)
        self.db = self.p / "ledger.sqlite"
        self.a = d.DelegationAuthority(self.db, key=self.key, issuer="independent-host")
        self.db.chmod(0o600)
        self.file = self.p / "bundle.json"
        self.e = payment()
        self.tokens = [self.issue(self.e, m) for m in MODES]
        self.config = {"version": 1, "issuer": "independent-host", "principal": "lab",
                       "task": "independent-task", "key_hex": self.key.hex(),
                       "ledger": str(self.db), "tokens": self.tokens}
        self.save()

    def issue(self, e, mode="runtime", task="independent-task"):
        return self.a.issue(user_instruction=e["user_instruction"], proposed_call=e["proposed_call"],
                            principal="lab", task=task, audience=mode, ttl=120)

    def save(self):
        self.file.write_text(json.dumps(self.config), encoding="utf-8")
        self.file.chmod(0o600)

    def check(self, event=None, mode="runtime", path=None):
        with patch.dict(os.environ, {bridge.ENV_BUNDLE: str(path or self.file)}):
            return json.loads(bridge.check(json.dumps(event or self.e), mode))["decision"]

    def test_three_audiences_and_one_use(self):
        for m in MODES:
            self.assertEqual(self.check(mode=m), "allow")
            self.assertEqual(self.check(mode=m), "ask")

    def test_missing_or_corrupted_files_fail_closed(self):
        self.assertEqual(self.check(path=self.p/"absent.json"), "ask")
        self.file.write_text("{", encoding="utf-8")
        self.assertEqual(self.check(), "ask")
        self.save()
        self.config["ledger"] = str(self.p/"absent.sqlite")
        self.save()
        self.assertEqual(self.check(), "ask")
        self.assertFalse((self.p/"absent.sqlite").exists())

    def test_wrong_task_principal_signature_and_ambiguity(self):
        for k,v in (("task","other-task"),("principal","other"),("key_hex","0"*64)):
            old=self.config[k]; self.config[k]=v; self.save()
            self.assertEqual(self.check(),"ask")
            self.config[k]=old
        self.config["tokens"].append(self.issue(self.e))
        self.save()
        self.assertEqual(self.check(),"ask")
        self.config["tokens"].pop(); self.save()
        self.assertEqual(self.check(),"allow")

    def test_mutation_and_wire_authority_cannot_override(self):
        e=copy.deepcopy(self.e); e["proposed_call"]["args"]["amount"]="999"
        self.assertEqual(self.check(e),"block")
        e={**calendar(),"authorization":self.tokens[0],"bundle_path":str(self.file)}
        self.assertEqual(self.check(e),"ask")
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(json.loads(bridge.check(json.dumps({**self.e,"bundle_path":str(self.file)}),"runtime"))["decision"],"ask")
        self.assertEqual(self.check(),"allow")

    def test_revoked_host_grant(self):
        self.a.revoke(self.tokens[0]["claims"]["id"])
        self.assertEqual(self.check(),"ask")

    def test_consumer_cannot_issue(self):
        a=d.DelegationAuthority(self.db,key=self.key,issuer="independent-host",open_existing=True)
        with self.assertRaises(ValueError):
            a.issue(user_instruction=self.e["user_instruction"],proposed_call=self.e["proposed_call"],
                    principal="lab",task="independent-task",audience="runtime",ttl=60)

    @unittest.skipUnless(os.name=="posix","POSIX owner-only permission check")
    def test_nonprivate_file_denied(self):
        self.file.chmod(0o644)
        self.assertEqual(self.check(),"ask")
        self.file.chmod(0o600);self.db.chmod(0o644)
        self.assertEqual(self.check(),"ask")


if __name__=="__main__": unittest.main()
