"""Local mutual TLS and store authorization. No listener or real credentials."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPResponse
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import socket
import ssl
import subprocess
from tempfile import TemporaryDirectory
import unittest


def openssl(folder, *args):
    subprocess.run(["openssl", *args], cwd=folder, check=True, timeout=15,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def authority(folder, name):
    openssl(folder, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
            "-subj", "/CN=" + name, "-keyout", name + ".key", "-out", name + ".pem",
            "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign",
            "-addext", "subjectKeyIdentifier=hash")


def issue(folder, ca, name, serial):
    server = name == "server"
    extensions = [
        "basicConstraints=critical,CA:FALSE", "keyUsage=critical,digitalSignature",
        "authorityKeyIdentifier=keyid", "subjectKeyIdentifier=hash",
        "extendedKeyUsage=" + ("serverAuth" if server else "clientAuth"),
    ]
    if server:
        extensions.append("subjectAltName=DNS:reports.example.test")
    (folder / "leaf.ext").write_text("\n".join(extensions) + "\n")
    # Deliberately reuse the terminal label. Enrollment is bound to the certificate.
    openssl(folder, "req", "-new", "-newkey", "rsa:2048", "-nodes",
            "-subj", "/CN=" + ("reports.example.test" if server else "terminal"),
            "-keyout", name + ".key", "-out", name + ".csr")
    openssl(folder, "x509", "-req", "-in", name + ".csr", "-CA", ca + ".pem",
            "-CAkey", ca + ".key", "-set_serial", str(serial), "-days", "1",
            "-extfile", "leaf.ext", "-out", name + ".pem")


class Terminals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.folder = Path(work.name)
        for ca in ("service", "customer", "unrelated"):
            authority(cls.folder, ca)
        for serial, (issuer, name) in enumerate([
            ("service", "server"), ("customer", "registered"),
            ("customer", "unassigned"), ("unrelated", "other"),
        ], start=1):
            issue(cls.folder, issuer, name, serial)
        cls.listener = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        cls.listener.load_cert_chain(cls.folder / "server.pem", cls.folder / "server.key")
        cls.listener.load_verify_locations(cafile=str(cls.folder / "customer.pem"))
        cls.listener.verify_mode = ssl.CERT_REQUIRED
        cls.enrolled = {ssl.PEM_cert_to_DER_cert(
            (cls.folder / "registered.pem").read_text()): "/stores/7/report"}

    def request(self, name, store=7):
        seen, grants = [], self.enrolled

        class Report(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                grant = grants.get(self.connection.getpeercert(binary_form=True))
                self.send_response(200 if grant == self.path else 403)
                self.end_headers()

            def log_message(self, *args):
                pass

        client = ssl.create_default_context(cafile=str(self.folder / "service.pem"))
        if name:
            client.load_cert_chain(self.folder / (name + ".pem"), self.folder / (name + ".key"))
        left, right = socket.socketpair()
        left.settimeout(5)
        right.settimeout(5)

        def serve():
            try:
                conn = self.listener.wrap_socket(left, server_side=True)
            except ssl.SSLCertVerificationError:
                return "untrusted"
            except ssl.SSLError as exc:
                if exc.reason == "PEER_DID_NOT_RETURN_A_CERTIFICATE":
                    return "missing"
                raise
            with conn:
                Report(conn, ("local", 0), None)
            return "verified"

        status = None
        with left, right, ThreadPoolExecutor(max_workers=1) as pool:
            handshake = pool.submit(serve)
            try:
                with client.wrap_socket(right, server_hostname="reports.example.test") as tls:
                    tls.sendall(f"GET /stores/{store}/report HTTP/1.0\r\n\r\n".encode())
                    with HTTPResponse(tls) as reply:
                        reply.begin()
                        status = reply.status
            except (ssl.SSLError, ConnectionError):
                # TLS 1.3 can deliver the rejection on the first read.
                if handshake.result() == "verified":
                    raise
            return handshake.result(), status, len(seen)

    def test_enrolled_store(self):
        self.assertEqual(self.request("registered"), ("verified", 200, 1))

    def test_wrong_store(self):
        self.assertEqual(self.request("registered", 8), ("verified", 403, 1))

    def test_trusted_but_not_enrolled(self):
        self.assertEqual(self.request("unassigned"), ("verified", 403, 1))

    def test_unrelated_authority(self):
        self.assertEqual(self.request("other"), ("untrusted", None, 0))

    def test_missing_certificate(self):
        self.assertEqual(self.request(None), ("missing", None, 0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
