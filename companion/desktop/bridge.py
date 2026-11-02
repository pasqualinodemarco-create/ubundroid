"""Experimental pairing service; deliberately exposes no file/control APIs."""
import datetime
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlencode
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

VERSION = '0.2.0-dev1'

def private_write(path, data):
    tmp = path.with_suffix(path.suffix + '.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as stream:
        os.chmod(tmp, 0o600)
        stream.write(data)
    os.replace(tmp, path)

class Bridge:
    def __init__(self, directory, approve, bind='0.0.0.0', port=38473):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.directory, 0o700)
        self.approve = approve
        self.lock = threading.Lock()
        self.invite = None
        self.cert, self.key = self.directory / 'certificate.pem', self.directory / 'key.pem'
        if not self.cert.exists() or not self.key.exists():
            key = ec.generate_private_key(ec.SECP256R1())
            name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'UBUNDROID Companion')])
            now = datetime.datetime.now(datetime.timezone.utc)
            cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                    .public_key(key.public_key()).serial_number(x509.random_serial_number())
                    .not_valid_before(now - datetime.timedelta(minutes=1))
                    .not_valid_after(now + datetime.timedelta(days=3650))
                    .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                    .sign(key, hashes.SHA256()))
            private_write(self.key, key.private_bytes(serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode())
            private_write(self.cert, cert.public_bytes(serialization.Encoding.PEM).decode())
        cert = x509.load_pem_x509_certificate(self.cert.read_bytes())
        self.fingerprint = cert.fingerprint(hashes.SHA256()).hex()
        self.registry_path = self.directory / 'devices.json'
        self.devices = json.loads(self.registry_path.read_text()) if self.registry_path.exists() else {}
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(str(self.cert), str(self.key))
        bridge = self
        class Server(ThreadingHTTPServer):
            daemon_threads = True
            def handle_error(self, request, client_address):
                error = __import__('sys').exc_info()[1]
                if not isinstance(error, (ConnectionError, ssl.SSLError, TimeoutError)):
                    super().handle_error(request, client_address)
            def get_request(self):
                client, address = super().get_request()
                client.settimeout(10)
                try:
                    return context.wrap_socket(client, server_side=True), address
                except Exception:
                    client.close()
                    raise
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass  # Never log bearer credentials or invitation URLs.
            def send_json(self, status, payload):
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(data)
            def do_POST(self):
                if self.path != '/v1/pair':
                    return self.send_json(404, {'error': 'Risorsa assente'})
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if not 0 < length <= 4096:
                        raise ValueError()
                    body = json.loads(self.rfile.read(length))
                    token, name = body.get('invite', ''), body.get('name', '')
                    if not isinstance(token, str) or not isinstance(name, str) or not 1 <= len(name) <= 80:
                        raise ValueError()
                except (ValueError, AttributeError, TypeError):
                    return self.send_json(400, {'error': 'Richiesta non valida'})
                with bridge.lock:
                    invite = bridge.invite
                    if not invite or time.monotonic() >= invite[1] or not hmac.compare_digest(token.encode(), invite[0].encode()):
                        return self.send_json(403, {'error': 'Invito scaduto o già utilizzato: creane uno nuovo sul PC'})
                    bridge.invite = None
                if not bridge.approve(name, self.client_address[0]):
                    return self.send_json(403, {'error': 'Associazione rifiutata o conferma scaduta'})
                device_id, bearer = secrets.token_hex(16), secrets.token_urlsafe(32)
                with bridge.lock:
                    bridge.devices[device_id] = {'name': name, 'token_hash': hashlib.sha256(bearer.encode()).hexdigest()}
                    try:
                        bridge.save()
                    except OSError:
                        del bridge.devices[device_id]
                        return self.send_json(500, {'error': 'Impossibile salvare l’associazione'})
                self.send_json(200, {'device_id': device_id, 'token': bearer, 'version': VERSION})
            def do_GET(self):
                if self.path != '/v1/status':
                    return self.send_json(404, {'error': 'Risorsa assente'})
                auth = self.headers.get('Authorization', '')
                digest = hashlib.sha256(auth.removeprefix('Bearer ').encode()).hexdigest()
                with bridge.lock:
                    known = auth.startswith('Bearer ') and any(hmac.compare_digest(digest, d['token_hash']) for d in bridge.devices.values())
                self.send_json(200 if known else 401, {'connected': bool(known), 'version': VERSION})
        self.server = Server((bind, port), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
    def save(self):
        private_write(self.registry_path, json.dumps(self.devices, ensure_ascii=False, indent=2))
    def new_invite(self, host):
        ipaddress.IPv4Address(host)
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.invite = (token, time.monotonic() + 300)
        return 'ubundroid://pair?' + urlencode({'host': host, 'port': self.port, 'fp': self.fingerprint, 'invite': token})
    def revoke_all(self):
        with self.lock:
            self.devices.clear()
            self.invite = None
            self.save()
    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

def lan_address():
    # UDP connect selects a route without sending data to the target.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(('192.0.2.1', 9))
            return sock.getsockname()[0]
        except OSError:
            return '127.0.0.1'
