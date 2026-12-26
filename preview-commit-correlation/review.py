"""Check a synthetic preview response and a loopback app's own build marker."""
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from threading import Thread
from unittest import TestCase, main
from uuid import UUID


# The reviewer records the intended attempt independently, before opening the URL.
EXPECTED = {
    "app_id": str(UUID(int=1)),
    "id": str(UUID(int=2)),
    "latest_commit_sha": "a" * 40,
    "latest_deploy_id": str(UUID(int=3)),
    "latest_deploy_status": "live",
}
# An application-defined response bound to this build in the fixture.
# Floo does not create a /version route for the app.
MARKER = {"commit": EXPECTED["latest_commit_sha"], "build": "returns-2"}


def review(read_preview, read_route, expected, marker):
    def matches(snapshot):
        return all(value and snapshot.get(field) == value for field, value in expected.items())

    if not matches(read_preview()):
        return "wrong preview or attempt"
    if read_route() != marker:
        return "wrong build"
    if not matches(read_preview()):
        return "preview changed"
    return "ready for functional checks"


@contextmanager
def app(response):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/version":
                self.send_error(404)
                return
            body = json.dumps(response).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.02,))
        thread.start()

        def read():
            client = HTTPConnection(*server.server_address, timeout=3)
            try:
                client.request("GET", "/version")
                with client.getresponse() as result:
                    if result.status != 200:
                        raise RuntimeError(result.status)
                    return json.load(result)
            finally:
                client.close()

        try:
            yield read
        finally:
            server.shutdown()
            thread.join()


class Review(TestCase):
    def test_stable_preview(self):
        with app(MARKER) as read:
            self.assertEqual(review(lambda: EXPECTED, read, EXPECTED, MARKER),
                             "ready for functional checks")

    def test_wrong_attempt_never_opens_the_app(self):
        for changes in ({"id": str(UUID(int=4))}, {"app_id": str(UUID(int=5))},
                        {"latest_commit_sha": "b" * 40}, {"latest_deploy_id": str(UUID(int=6))},
                        {"latest_deploy_status": "building"}, {"latest_deploy_status": "failed"},
                        {"latest_deploy_id": None}):
            with self.subTest(changes=changes):
                self.assertEqual(review(lambda: EXPECTED | changes, self.fail, EXPECTED, MARKER),
                                 "wrong preview or attempt")

    def test_http_200_same_commit_old_build(self):
        with app(MARKER | {"build": "returns-1"}) as read:
            self.assertEqual(review(lambda: EXPECTED, read, EXPECTED, MARKER), "wrong build")

    def test_same_commit_redeployed_while_reviewing(self):
        responses = iter([EXPECTED, EXPECTED | {"latest_deploy_id": str(UUID(int=7))}])
        with app(MARKER) as read:
            self.assertEqual(review(responses.__next__, read, EXPECTED, MARKER), "preview changed")


if __name__ == "__main__":
    main(verbosity=2)
