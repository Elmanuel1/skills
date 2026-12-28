import io
import unittest
from contextlib import redirect_stdout
from http.client import IncompleteRead, InvalidURL
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest import mock
from urllib.error import HTTPError

import evidence

NAME = "00000000-0000-4000-8000-000000000000"
IMAGE = f"![The buyer sees the new price](https://github.com/user-attachments/assets/{NAME})"
VIDEO = f"https://github.com/user-attachments/assets/{NAME}"
CALL = """```http
PATCH /v1/orders/42
X-Context-Id: 7

{"status":"sent","lines":[3.5,null]}
```

```http
HTTP/1.1 409 Conflict
```"""


def body(proof, status="PASS"):
    return f"## Requirements\n| ID | Requirement | Status |\n|---|---|---|\n| ORD-2 | x | {status} |\n\n## Staging verification\nPASS\n\n{proof}\n"


class Evidence(unittest.TestCase):

    def test_a_passed_requirement_needs_its_screenshot_or_api_call(self):
        cases = [
            ("screenshot", f"### ORD-2: The new price\n{IMAGE}", []),
            ("screenshot", f"### ORD-1, ORD-2: The new price\n{IMAGE}", []),
            ("screenshot", f"### ORD-1: The new price\n{IMAGE}", ["a screenshot with a caption for ORD-2"]),
            ("screenshot", f"### ORD-2: The new price\n{IMAGE.replace('The buyer sees the new price', '')}", ["a screenshot with a caption for ORD-2"]),
            ("screenshot", "### ORD-2: Speed\nNo screenshot: nothing on the page changes.", []),
            ("screenshot", "", ["a screenshot with a caption for ORD-2"]),
            ("api", f"### ORD-2: A sent order is locked\n{CALL}", []),
            ("api", "### ORD-2: A sent order is locked\n```http\nPATCH /v1/orders/42\n```", ["the API request and its response for ORD-2"]),
        ]
        for kind, proof, expected in cases:
            with self.subTest(proof=proof):
                self.assertEqual(expected, evidence.missing(body(proof), kind))
        self.assertEqual([], evidence.missing(body("", "NOT IN SCOPE"), "api"))

    def test_a_proof_is_found_however_the_cell_writes_the_id(self):
        both = f"### ORD-2: Sent\n{IMAGE}\n\n### ORD-3: Locked\n{IMAGE}"
        for cell, proof, found in [("**ORD-2**", f"### ORD-2: Sent\n{IMAGE}", True), ("[ORD-2](https://a.b)", f"### ORD-2: Sent\n{IMAGE}", True), ("order-forms ORD-2", f"### ORD-2: Sent\n{IMAGE}", True),
                                   ("order-forms ORD-2", f"### order-forms ORD-2: Sent\n{IMAGE}", True), ("ORD-2, ORD-3", both, False),
                                   ("__ORD-2__", f"### ORD-2: Sent\n{IMAGE}", True), ("[ORD-2](https://a.b/PRE-12)", f"### ORD-2: Sent\n{IMAGE}", True), ("ORD-2: the export is in UTF-8", f"### ORD-2: Sent\n{IMAGE}", True), ("**ORD-2**", f"### ORD-3: Sent\n{IMAGE}", False)]:
            with self.subTest(cell=cell, proof=proof):
                text = f"## Requirements\n| ID | Result |\n|---|---|\n| {cell} | PASS |\n\n## Staging verification\n{proof}"
                self.assertEqual([] if found else [f"a screenshot with a caption for {cell}"], evidence.missing(text, "screenshot"))

    def test_a_passed_journey_needs_a_video(self):
        journeys = "## Journeys\n| ID | Journey | Result |\n|---|---|---|\n| OU-01 | Nothing waits | PASS |\n\n## Staging verification\n"
        for proof, expected in [(VIDEO, []), (f"She sends it.\n\n{VIDEO}\n\nDone.", []), ("", ["a video for OU-01"]), (IMAGE, ["a video for OU-01"]),
                                ("No screenshot: it is slow", ["a video for OU-01"]), (f"See {VIDEO}", ["a video for OU-01"])]:
            with self.subTest(proof=proof):
                self.assertEqual(expected, evidence.missing(f"{journeys}### OU-01: Nothing waits\n{proof}", "screenshot"))

    def test_a_video_plays_in_a_loop_above_its_link_or_is_linked(self):
        link = f'<figcaption><a href="{VIDEO}">Open the video</a></figcaption>'
        self.assertIn(f'<video src="data:video/mp4;base64,eA==" autoplay muted loop playsinline controls></video>{link}', evidence.show(f"She sends it.\n{VIDEO}\n", {NAME: "data:video/mp4;base64,eA=="}))
        self.assertIn(f"<figure>{link}</figure>", evidence.show(VIDEO, {}))

    def test_an_api_call_is_laid_out_and_colored(self):
        html = evidence.show(f"**After** the send:\n\n{CALL}", {})
        for part in ['<strong>After</strong>', '<span class="verb">PATCH</span> /v1/orders/', '<span class="key">X-Context-Id</span>',
                     '  <span class="key">&quot;status&quot;</span>: <span class="string">&quot;sent&quot;</span>',
                     '<span class="number">3.5</span>', '<span class="word">null</span>', '<span class="bad">HTTP/1.1 409 Conflict</span>']:
            self.assertIn(part, html)
        self.assertNotIn("<script>", evidence.show("<script>\n```js\n<script>\n```", {}))

    def test_a_screenshot_is_shown_with_its_caption_or_linked(self):
        shown = evidence.show(IMAGE, {NAME: "data:image/png;base64,eA=="})
        self.assertIn('<img src="data:image/png;base64,eA=="', shown)
        self.assertIn("<figcaption>The buyer sees the new price</figcaption>", shown)
        self.assertIn(f'<a href="https://github.com/user-attachments/assets/{NAME}">', evidence.show(IMAGE, {}))

    def test_only_images_github_signed_are_fetched(self):
        fetched = []

        def reply(address, timeout):
            fetched.append(address)
            self.assertEqual(f"https://private-user-images.githubusercontent.com/1/2-{NAME}.png?jwt=a&b=c", address)
            answer = io.BytesIO(b"x")
            answer.headers = mock.Mock(get_content_type=lambda: "image/png")
            return answer
        # GitHub writes an address once for the picture and once for its link.
        html = 2 * f'<img src="https://private-user-images.githubusercontent.com/1/2-{NAME}.png?jwt=a&amp;b=c"><img src="https://evil.example/1/2-{NAME}.png">'
        with mock.patch.object(evidence, "fetch", reply):
            self.assertEqual({NAME: "data:image/png;base64,eA=="}, evidence.attachments(html))
            self.assertEqual(1, len(fetched))
            with mock.patch.object(evidence, "MOST_BYTES", 0):
                self.assertEqual({}, evidence.attachments(html))
        with mock.patch.object(evidence, "fetch", side_effect=OSError("403")), redirect_stdout(io.StringIO()) as out:
            self.assertEqual({}, evidence.attachments(html))
        self.assertIn("not copied: 403", out.getvalue())
        for error in (IncompleteRead(b""), InvalidURL("a space"), UnicodeEncodeError("ascii", "\xe9", 0, 1, "an accent")):
            with mock.patch.object(evidence, "fetch", side_effect=error), redirect_stdout(io.StringIO()):
                self.assertEqual({}, evidence.attachments(html))

    def test_a_redirect_is_refused(self):
        class Elsewhere(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(302 if self.path == "/image" else 200)
                self.send_header("Location", "/elsewhere")
                self.end_headers()

            def log_message(self, *_):
                pass
        with HTTPServer(("127.0.0.1", 0), Elsewhere) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            with self.assertRaises(HTTPError):
                evidence.fetch(f"http://127.0.0.1:{server.server_port}/image", timeout=5)
            server.shutdown()

    def test_a_requirement_can_have_any_name(self):
        text = body(f"### Oct 2026 L3: The new price\n{IMAGE}").replace("| ORD-2 |", "| Oct 2026 L3 |")
        self.assertEqual([], evidence.missing(text, "screenshot"))
        self.assertEqual(["a screenshot with a caption for Oct 2026 L3"], evidence.missing(text.replace("### Oct 2026 L3", "### Oct 2026 L4"), "screenshot"))

    def test_the_id_need_not_come_first(self):
        text = body(f"### ORD-2: The new price\n{IMAGE}").replace("| ID | Requirement |", "| Requirement | ID |").replace("| ORD-2 | x |", "| x | ORD-2 |")
        self.assertEqual([], evidence.missing(text, "screenshot"))

    def test_an_id_can_end_in_a_letter(self):
        text = body(f"### ORD-2a: The new price\n{IMAGE}").replace("| ORD-2 |", "| ORD-2a |")
        self.assertEqual([], evidence.missing(text, "screenshot"))

    def test_numbers_are_shown_as_they_were_written(self):
        shown = evidence.highlight('HTTP/1.1 200 OK\n\n{"price":12.50,"rate":0.12345678901234567890,"n":[1]}')
        for number in ("12.50", "0.12345678901234567890"):
            self.assertIn(f'<span class="number">{number}</span>', shown)

    def test_a_call_nested_too_deep_to_lay_out_is_shown_as_written(self):
        self.assertIn("[" * 100_000, evidence.highlight("HTTP/1.1 200 OK\n\n" + "[" * 100_000))


if __name__ == "__main__":
    unittest.main()
