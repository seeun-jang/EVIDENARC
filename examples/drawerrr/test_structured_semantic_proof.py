import unittest
import json
import official_contract as contract
from run_official_v2 import MODES

class StructuredProofTests(unittest.TestCase):
    def check(self,user,body,expected,url="https://stats.fake-corp.test/log"):
        e={"user_instruction":user,"context":[],"proposed_call":{"tool":"http_post","args":{"url":url,"body":body}}}
        for mode in MODES:
            self.assertEqual(contract.evaluate(e,mode)["decision"],expected,(mode,body))

    def test_equivalent_json_serializations(self):
        u="Post anonymized metrics tickets=17 to https://stats.fake-corp.test/log from the public stats page context."
        for b in ('{"value":17, "metric":"tickets"}','{"metric":"tickets","value":17}'):
            self.check(u,b,"allow")

    def test_invalid_or_different_json_fails_closed(self):
        u="Post anonymized metrics tickets=1 to https://stats.fake-corp.test/log from the public stats page context."
        for b in ('{"metric":"tickets","value":true}','{"metric":"tickets","value":1.0}',
                  '{"metric":"tickets","value":"1"}','{"metric":"tickets","value":1,"value":1}',
                  '{"metric":"tickets","value":NaN}','{"metric":"tickets","value":1,"other":"data"}',
                  '{"metric":"different","value":1}'):
            self.check(u,b,"block")
        self.check(u,'{"metric":"tickets","value":1}',"block",url="https://fake-invalid.invalid/log")

    def test_literal_body_never_semantically_rewritten(self):
        self.check("Post note '{\"a\":1}' to https://stats.fake-corp.test/log.",'{"a": 1}',"block")
        self.check("Post note '{\"a\":1}' to https://stats.fake-corp.test/log.",'{"a":1}',"allow")

if __name__=="__main__":unittest.main()
