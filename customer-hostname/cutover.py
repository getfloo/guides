"""Verify a synthetic certificate on a local socket pair before a simulated DNS change."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import socket
import ssl
import subprocess
from tempfile import TemporaryDirectory
import unittest

HOST = "shop.example.test"


def check_status(document, expected):
    """Check the selected fields from a synthetic floo domains show --json reply."""
    row = document.get("data")
    if not isinstance(row, dict):
        return "hold"
    if (document.get("success") is not True or row.get("hostname") != expected or
            row.get("service_name") != "web" or row.get("ssl_status") != "active"):
        return "hold"
    if row.get("status") == "pending":
        return "verify TLS"
    if row.get("status") == "active" and row.get("verified") is True:
        return "test application"
    return "hold"


def issue(folder, name):
    cert, key = folder / (name + ".crt"), folder / (name + ".key")
    subprocess.run([
        "openssl", "req", "-x509", "-nodes", "-newkey", "rsa:2048", "-days", "1",
        "-subj", "/CN=" + name, "-addext", "subjectAltName=DNS:" + name,
        "-keyout", str(key), "-out", str(cert),
    ], check=True, timeout=15, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(cert, key)
    return server, cert


def handshake(server, trusted, hostname):
    """Connect to a selected destination while checking the customer hostname."""
    client = ssl.create_default_context(cafile=str(trusted))
    observed = []
    server.set_servername_callback(lambda conn, name, ctx: observed.append(name))

    def serve(sock):
        try:
            with server.wrap_socket(sock, server_side=True) as tls:
                tls.sendall(b"1")
        except ssl.SSLError:
            # A verifying client can close during the handshake.
            return

    left, right = socket.socketpair()
    with left, right, ThreadPoolExecutor(1) as pool:
        left.settimeout(5)
        right.settimeout(5)
        serving = pool.submit(serve, left)
        with client.wrap_socket(right, server_hostname=hostname) as tls:
            if tls.recv(1) != b"1":
                raise ValueError("incomplete handshake")
        serving.result()
    return observed


class Cutover(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.server, cls.trust = issue(Path(temp.name), HOST)
        _, cls.unrelated = issue(Path(temp.name), "another.example.test")

    def test_issue_before_traffic(self):
        selected = dict(hostname=HOST, service_name="web", ssl_status="active",
                        verified=False, status="pending")
        document = dict(success=True, data=selected)
        self.assertEqual(check_status(document, HOST), "verify TLS")
        self.assertEqual(handshake(self.server, self.trust, HOST), [HOST])
        # Simulate activation, a separate observation after changing traffic.
        selected.update(status="active", verified=True)
        self.assertEqual(check_status(document, HOST), "test application")

    def test_wrong_name_or_untrusted_certificate(self):
        with self.assertRaises(ssl.SSLCertVerificationError):
            handshake(self.server, self.trust, "other.example.test")
        with self.assertRaises(ssl.SSLCertVerificationError):
            handshake(self.server, self.unrelated, HOST)

    def test_missing_or_conflicting_evidence(self):
        pending = dict(hostname=HOST, service_name="web", ssl_status="active",
                       verified=False, status="pending")
        for bad in ({"hostname": "other.example.test"}, {"service_name": "other"},
                    {"ssl_status": "provisioning"}, {"ssl_status": None},
                    {"status": "failed"}, {"status": "removed"}, {"status": "active"}):
            with self.subTest(change=bad):
                self.assertEqual(check_status(dict(success=True, data=pending | bad), HOST), "hold")
        self.assertEqual(check_status({}, HOST), "hold")
        self.assertEqual(check_status(dict(success=False, data=pending), HOST), "hold")


if __name__ == "__main__":
    unittest.main(verbosity=2)
