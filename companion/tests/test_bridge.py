import hashlib
import http.client
import json
from pathlib import Path
import ssl
import sys
import tempfile
import time
import unittest
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from bridge import Bridge

class PairingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.approvals = []
        self.allow = True
        def approve(name, host):
            self.approvals.append((name, host))
            return self.allow
        self.approve = approve
        self.bridge = Bridge(self.temp.name, approve, bind='127.0.0.1', port=0)
    def tearDown(self):
        self.bridge.close()
        self.temp.cleanup()
    def invite(self):
        return parse_qs(urlparse(self.bridge.new_invite('127.0.0.1')).query)['invite'][0]
    def request(self, method, path, body=None, bearer=None, pin=None):
        # The test client validates the exact fingerprint before sending any credentials.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        connection = http.client.HTTPSConnection('127.0.0.1', self.bridge.port, context=context, timeout=3)
        try:
            connection.connect()
            actual = hashlib.sha256(connection.sock.getpeercert(binary_form=True)).hexdigest()
            if actual != (pin or self.bridge.fingerprint):
                raise ssl.SSLError('Identità del PC cambiata')
            headers = {'Content-Type': 'application/json'}
            if bearer: headers['Authorization'] = 'Bearer ' + bearer
            connection.request(method, path, json.dumps(body) if body is not None else None, headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally: connection.close()
    def pair(self, token=None):
        return self.request('POST', '/v1/pair', {'invite': token or self.invite(), 'name': 'moto g84 5G'})
    def test_pair_and_authenticated_status(self):
        code, result = self.pair()
        self.assertEqual(code, 200)
        self.assertEqual(self.approvals, [('moto g84 5G', '127.0.0.1')])
        self.assertEqual(self.request('GET', '/v1/status', bearer=result['token'])[0], 200)
        self.assertEqual(self.request('GET', '/v1/status')[0], 401)
    def test_replay_rejected(self):
        token=self.invite()
        self.assertEqual(self.pair(token)[0],200)
        self.assertEqual(self.pair(token)[0],403)
        self.assertEqual(len(self.approvals),1)
    def test_expired_and_wrong_invite(self):
        token=self.invite()
        self.assertEqual(self.pair('wrong')[0],403)
        self.bridge.invite=(token,time.monotonic()-1)
        self.assertEqual(self.pair(token)[0],403)
        self.assertEqual(self.approvals,[])
    def test_new_invite_invalidates_previous(self):
        old=self.invite(); new=self.invite()
        self.assertEqual(self.pair(old)[0],403)
        self.assertEqual(self.pair(new)[0],200)
    def test_denial_and_revoke(self):
        self.allow=False
        self.assertEqual(self.pair()[0],403)
        self.assertFalse(self.bridge.devices)
        self.allow=True
        code,result=self.pair()
        self.bridge.revoke_all()
        self.assertEqual(self.request('GET','/v1/status',bearer=result['token'])[0],401)
    def test_persistence_hash_and_permissions(self):
        _,result=self.pair()
        original_pin=self.bridge.fingerprint
        registry=Path(self.temp.name,'devices.json')
        self.assertNotIn(result['token'],registry.read_text())
        self.assertEqual(registry.stat().st_mode & 0o777,0o600)
        self.assertEqual(Path(self.temp.name,'key.pem').stat().st_mode & 0o777,0o600)
        self.bridge.close()
        self.bridge=Bridge(self.temp.name,self.approve,bind='127.0.0.1',port=0)
        self.assertEqual(self.bridge.fingerprint,original_pin)
        self.assertEqual(self.request('GET','/v1/status',bearer=result['token'])[0],200)
    def test_pin_mismatch_before_credentials(self):
        with self.assertRaises(ssl.SSLError):
            self.request('POST','/v1/pair',{'invite':self.invite(),'name':'Test'},pin='0'*64)
        self.assertEqual(self.approvals,[])
    def test_invalid_body_and_absent_apis(self):
        for body in ({'invite':None,'name':'Test'},[],{'invite':'x','name':'x'*81}):
            self.assertEqual(self.request('POST','/v1/pair',body)[0],400)
        self.assertEqual(self.request('GET','/v1/files')[0],404)
    def test_persistence_failure_does_not_authorize(self):
        def fail(): raise OSError('disk full')
        self.bridge.save=fail
        self.assertEqual(self.pair()[0],500)
        self.assertFalse(self.bridge.devices)
    def test_invalid_host(self):
        with self.assertRaises(ValueError): self.bridge.new_invite('host.example')

if __name__ == '__main__': unittest.main()
