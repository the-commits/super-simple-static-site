# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import base64
import http.client
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

from scaffolded import Scaffolded

from ssss.serve.answers import with_script_first
from ssss.serve.program import another_port
from ssss.serve.server import Server, hosts_at
from ssss.serve.watcher import Watcher
from ssss.serve.websocket import accepted, frame

SCRIPT = re.compile(rb'<script src="/\.ssss/reload\.js" data-page="\w+" data-version="(\w+)"></script>')


class Watching(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "built").mkdir()
        self.write("page.md", "Tea")
        self.watcher = Watcher(lambda: ([self.root], [self.root / "built"], True))

    def write(self, name, text):
        (self.root / name).write_text(text, encoding="utf-8")

    def test_a_change_is_told_once_when_it_is_finished(self):
        self.assertEqual(self.watcher.changes(), set())
        self.write("page.md", "Green tea")
        self.assertEqual(self.watcher.changes(), set())
        self.write("page.md", "Green tea and milk")
        self.assertEqual(self.watcher.changes(), set())
        self.assertEqual(self.watcher.changes(), {str(self.root / "page.md")})
        self.assertEqual(self.watcher.changes(), set())

    def test_new_and_removed_files_are_changes(self):
        self.write("new.md", "")
        (self.root / "page.md").unlink()
        self.watcher.changes()
        self.assertEqual(self.watcher.changes(), {str(self.root / name) for name in ("new.md", "page.md")})

    def test_what_a_build_writes_is_no_change(self):
        self.write("built/index.html", "")
        self.assertEqual([self.watcher.changes() for _ in range(3)], [set()] * 3)

    def test_a_new_directory_is_a_change_but_not_what_its_time_says(self):
        (self.root / "notes").mkdir()
        self.watcher.changes()
        self.assertEqual(self.watcher.changes(), {str(self.root / "notes")})
        (self.root / "notes/.page.md.swp").write_text("An editor saves in this way", encoding="utf-8")
        self.assertEqual([self.watcher.changes() for _ in range(2)], [set()] * 2)

    def test_a_link_to_nowhere_and_a_missing_directory_are_no_mistakes(self):
        (self.root / "link.md").symlink_to("nowhere.md")
        watcher = Watcher(lambda: ([self.root, self.root / "missing"], [], True))
        self.assertEqual([watcher.changes() for _ in range(2)], [set()] * 2)


class WebSocketFrames(unittest.TestCase):
    def test_the_key_is_answered_as_the_standard_says(self):
        self.assertEqual(accepted("dGhlIHNhbXBsZSBub25jZQ=="), "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=")

    def test_a_text_is_put_in_one_frame(self):
        self.assertEqual(frame("Hello"), b"\x81\x05Hello")


class ScriptInPage(unittest.TestCase):
    def test_it_comes_before_everything_that_can_hide_it(self):
        for start in ("<!DOCTYPE html>", "\n<!-- <!doctype html> --> <!-- Tea -->\n<!doctype html>", "",
                      "<?xml version='1.0'?><!DOCTYPE html>", '<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0//EN"\n "x.dtd">'):
            for rest in ("\n<textarea>å", "<p>No end <!doctype html>", "<!-- no end", ""):
                self.assertEqual(with_script_first((start + rest).encode(), "S", "utf-8"), (start + "S" + rest).encode())

    def test_the_encoding_and_every_byte_stay(self):
        page, wanted = "<!doctype html>å", "<!doctype html>Så"
        for encoding in ("utf-8", "utf-8-sig", "latin-1", "utf-16", "utf-16-le", "utf-32"):
            self.assertEqual(with_script_first(page.encode(encoding), "S", encoding), wanted.encode(encoding), encoding)
        self.assertEqual(with_script_first(page.encode("utf-8-sig"), "S", "utf-8"), wanted.encode("utf-8-sig"))
        self.assertEqual(with_script_first(b"<!doctype html>\xff\xfe", "S", "utf-8"), b"<!doctype html>S\xff\xfe")

    def test_a_page_with_many_comments_takes_no_time(self):
        page = b"<!-- Tea -->" * 5000
        started = time.perf_counter()
        self.assertEqual(with_script_first(page, "S", "utf-8"), b"S" + page)
        self.assertLess(time.perf_counter() - started, 1)


class Hosts(unittest.TestCase):
    def test_the_usual_port_of_the_web_is_left_out_as_browsers_do(self):
        self.assertEqual(hosts_at(80), ["localhost", "127.0.0.1", "localhost:80", "127.0.0.1:80"])
        self.assertEqual(hosts_at(8000), ["localhost:8000", "127.0.0.1:8000"])


class Listener:
    def __init__(self, port, version, origin=None):
        self.socket = socket.create_connection(("127.0.0.1", port), timeout=10)
        host = "localhost:" + str(port)
        lines = ["GET /.ssss/changes?" + version + " HTTP/1.1", "Host: " + host, "Upgrade: websocket", "Connection: Upgrade",
                 "Sec-WebSocket-Version: 13", "Origin: " + (origin or "http://" + host),
                 "Sec-WebSocket-Key: " + base64.b64encode(os.urandom(16)).decode()]
        self.socket.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        self.file = self.socket.makefile("rb")
        self.status = int(self.file.readline().split()[1])
        while self.file.readline().strip():
            pass

    def frame(self):
        start = self.file.read(2)
        return start[0] & 15 if start else None, self.file.read(start[1]).decode("latin-1") if start else None

    def send(self, kind, text=b""):
        mask = b"\x01\x02\x03\x04"
        self.socket.sendall(bytes([128 | kind, 128 | len(text)]) + mask
                            + bytes(letter ^ mask[at % 4] for at, letter in enumerate(text)))

    def close(self):
        self.file.close()
        self.socket.close()

    def break_off(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        self.close()


class Served(Scaffolded):
    FLAGS = ()

    def setUp(self):
        super().setUp()
        self.page("tea.md", "# Tea\n")
        self.start()

    def start(self, *flags):
        self.program = subprocess.Popen([sys.executable, "-m", "ssss", "--serve", "0", *self.FLAGS, *flags], cwd=self.root,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(self.stop)
        self.port = int(re.search(r"http://localhost:(\d+)", self.told_until("http://localhost")).group(1))

    def told_until(self, text):
        told = ""
        while text not in told:
            line = self.program.stdout.readline()
            self.assertTrue(line, told)
            told += line
        return told

    def stop(self, how=signal.SIGINT):
        if self.program.poll() is None:
            self.program.send_signal(how)
        self.program.communicate(timeout=20)
        return self.program.returncode

    def ask(self, address, method="GET", **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        self.addCleanup(connection.close)
        connection.request(method, address, headers={"Host": "localhost:" + str(self.port)}
                           | {name.replace("_", "-"): value for name, value in headers.items()})
        answer = connection.getresponse()
        return answer.status, answer.headers, answer.read()

    def body(self, address):
        status, _, body = self.ask(address)
        self.assertEqual(status, 200, body)
        return body

    def version(self, address="/"):
        return SCRIPT.search(self.ask(address)[2]).group(1).decode()

    def listen(self, version=None, **options):
        listener = Listener(self.port, self.version() if version is None else version, **options)
        self.addCleanup(listener.close)
        return listener


class Pages(Served):
    def test_a_page_is_as_built_but_for_the_script_and_the_address(self):
        self.settings(site={"url": "http://localhost:" + str(self.port)})
        built = self.build()
        time.sleep(1)
        for address, name in (("/", "index.html"), ("/tea.html", "tea.html"), ("/blog/", "blog/index.html")):
            self.assertEqual(SCRIPT.sub(b"", self.body(address)), built[name], address)
        self.assertEqual(self.body("/static/css/theme.css"), built["static/css/theme.css"])
        self.assertEqual(self.body("/sitemap.xml"), built["sitemap.xml"])

    def test_the_browser_is_told_what_a_file_is(self):
        self.page("photo.webp", "not really")
        self.page("app.js", "")
        time.sleep(1)
        for address, kind in (("/", "text/html; charset=utf-8"), ("/static/css/theme.css", "text/css; charset=utf-8"),
                              ("/photo.webp", "image/webp"), ("/app.js", "text/javascript; charset=utf-8")):
            self.assertEqual(self.ask(address)[1]["Content-Type"], kind, address)

    def test_the_script_is_found_where_the_pages_say(self):
        address = re.search(rb'src="([^"]+)"', SCRIPT.search(self.body("/")).group()).group(1).decode()
        self.assertIn(b"WebSocket", self.body(address))

    def test_an_address_without_its_slash_leads_to_the_one_with(self):
        status, headers, _ = self.ask("/blog?a=1")
        self.assertEqual((status, headers["Location"]), (302, "/blog/"))

    def test_a_missing_page_is_told_and_comes_when_it_is_written(self):
        status, _, body = self.ask("/milk.html")
        self.assertEqual(status, 404)
        self.assertRegex(body, SCRIPT)
        self.page("404.md", "# Not here\n")
        time.sleep(1)
        status, _, body = self.ask("/milk.html")
        self.assertEqual(status, 404)
        self.assertIn(b"Not here", body)

    def test_only_the_head_is_sent_if_only_that_is_asked_for(self):
        connection = http.client.HTTPConnection("localhost", self.port, timeout=20)
        self.addCleanup(connection.close)
        answers = []
        for method in ("HEAD", "GET"):
            connection.request(method, "/")
            answer = connection.getresponse()
            answers.append((answer.status, answer.headers["Content-Length"], answer.read()))
        page = self.body("/")
        self.assertEqual(answers, [(200, str(len(page)), b""), (200, str(len(page)), page)])

    def test_a_part_of_a_file_can_be_asked_for(self):
        self.page("song.mp3", "0123456789")
        time.sleep(1)
        for asked, status, part in (("bytes=2-4", 206, b"234"), ("bytes=7-", 206, b"789"), ("bytes=-2", 206, b"89"),
                                    ("bytes=5-99", 206, b"56789"), ("bytes=20-", 416, b""), ("lines=1", 200, b"0123456789")):
            answer = self.ask("/song.mp3", Range=asked)
            self.assertEqual((answer[0], answer[2]), (status, part), asked)
        self.assertEqual(self.ask("/song.mp3", Range="bytes=2-4")[1]["Content-Range"], "bytes 2-4/10")


class CleanAddresses(Served):
    def start(self):
        self.settings(clean_urls=True)
        self.page("te \u00e5.md", "# With letters\n")
        super().start()

    def test_pages_are_found_without_an_extension(self):
        self.assertIn(b"Tea", self.body("/tea"))
        self.assertIn(b"With letters", self.body("/te%20%C3%A5"))
        self.assertEqual(self.ask("/tea/")[0], 404)


class Changes(Served):
    def test_a_saved_page_is_told_and_shown(self):
        listener = self.listen()
        self.page("tea.md", "# Green tea\n")
        kind, said = listener.frame()
        self.assertEqual((kind, said.split()[0]), (1, "reload"))
        self.assertIn(b"Green tea", self.body("/tea.html"))
        self.assertEqual(self.version(), said.split()[1])

    def test_a_stylesheet_is_told_apart(self):
        listener = self.listen()
        self.page("static/css/theme.css", "body { color: red }")
        self.assertEqual(listener.frame()[1].split()[0], "styles")
        self.assertIn(b"red", self.body("/static/css/theme.css"))

    def test_one_who_missed_a_change_is_told_at_once(self):
        self.assertEqual(self.listen("older").frame()[1].split()[0], "reload")

    def test_a_commit_is_told_since_it_can_change_dates(self):
        self.stop()
        git = ["git", "-c", "user.name=Someone", "-c", "user.email=someone@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run([*git, "init", "-q"], cwd=self.root, check=True)
        self.start()
        listener = self.listen()
        for command in (["add", "-A"], ["commit", "-q", "-m", "Tea"]):
            subprocess.run([*git, *command], cwd=self.root, check=True, capture_output=True)
        self.assertTrue(listener.frame()[1].startswith("reload"))

    def test_a_mistake_is_shown_until_it_is_corrected(self):
        for file, wrong in (("site/source/tea.md", "# Tea\n\n{{ 1 / 0 }} <b>\n"), ("ssss.yml", "site: [\n")):
            path = self.root / file
            right = path.read_text(encoding="utf-8")
            listener = self.listen()
            path.write_text(wrong, encoding="utf-8")
            listener.frame()
            status, _, body = self.ask("/tea.html")
            self.assertEqual(status, 500)
            self.assertIn(Path(file).name.encode(), body)
            self.assertNotIn(b"<b>", body)
            self.assertRegex(body, SCRIPT)
            path.write_text(right, encoding="utf-8")
            listener.frame()
            self.assertIn(b"Tea", self.body("/tea.html"))

    def test_a_mistake_in_the_first_plugin_can_be_corrected(self):
        plugin = self.root / "plugins/mine.py"
        listener = self.listen()
        plugin.parent.mkdir()
        listener.frame()
        plugin.write_text("def plugin(add, settings): add.nothing()\n")
        listener.frame()
        self.settings(plugins={"production": {"mine": None}})
        listener.frame()
        status, _, body = self.ask("/tea.html")
        self.assertEqual((status, b"plugin mine (mine.py, line 1)" in body), (500, True), body)
        plugin.write_text("def plugin(add, settings):\n    @add.function\n    def milk(): return 'White'\n")
        listener.frame()
        self.page("tea.md", "{{ milk() }}\n")
        listener.frame()
        self.assertIn(b"White", self.body("/tea.html"))

    def test_the_site_stays_as_it_was(self):
        self.settings(dates={"published": True})
        self.page("blog/new.md", "# New\n")
        time.sleep(1)
        before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        self.body("/blog/new.html")
        self.body("/rss.xml")
        self.assertEqual({path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}, before)

    def test_the_browser_can_ask_if_the_connection_works_and_end_it(self):
        listener = self.listen()
        listener.send(1, b"hello")
        listener.send(9, b"still there?")
        self.assertEqual(listener.frame(), (10, "still there?"))
        listener.send(8)
        self.assertEqual(listener.frame()[0], 8)
        self.assertEqual(listener.frame()[0], None)

    def test_a_browser_that_is_gone_disturbs_nobody(self):
        self.listen().close()
        self.listen().break_off()
        listener = self.listen()
        self.page("tea.md", "# Green tea\n")
        self.assertEqual(listener.frame()[1].split()[0], "reload")


class Strangers(Served):
    def test_another_host_is_refused(self):
        self.assertEqual(self.ask("/", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("/", Host="127.0.0.1:" + str(self.port))[0], 200)

    def test_another_site_can_link_but_not_read(self):
        self.assertEqual(self.ask("/", Sec_Fetch_Site="cross-site", Sec_Fetch_Mode="navigate")[0], 200)
        self.assertEqual(self.ask("/", Sec_Fetch_Site="cross-site", Sec_Fetch_Mode="no-cors")[0], 403)
        self.assertEqual(self.ask("/")[1]["Cross-Origin-Resource-Policy"], "same-origin")

    def test_another_site_gets_no_news(self):
        self.assertEqual(self.listen("x", origin="https://evil.example").status, 403)
        self.assertEqual(self.ask("/.ssss/changes")[0], 400)

    def test_files_outside_the_site_are_not_found(self):
        for address in ("/../ssss.yml", "/%2e%2e/ssss.yml", "/..%2f..%2fssss.yml", "//etc/passwd", "/_templates/blog.j2",
                        "/%00"):
            self.assertEqual(self.ask(address)[0], 404, address)

    def test_files_outside_the_site_are_not_found_with_files_from_plugins(self):
        self.stop()
        secret = self.root / "secret.txt"
        secret.write_text("secret")
        (self.root / "plugins").mkdir()
        (self.root / "plugins/more.py").write_text("def plugin(add, settings): add.files(lambda pages: {'data/a.txt': 'A'})\n")
        self.settings(plugins={"production": {"more": None}})
        self.start()
        self.assertEqual(self.body("/data/a.txt"), b"A")
        path, up = str(secret)[1:], "..%2f" * 20
        for address in ("//" + path, "/%2f" + path, "/" + up + path, "/data/" + up + path,
                        "/../pages/index.html", "/data", "/%00"):
            self.assertEqual(self.ask(address)[0], 404, address)


class Program(Served):
    def test_it_ends_without_leftovers(self):
        for how in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            with tempfile.TemporaryDirectory() as temporary:
                self.stop()
                os.environ["TMPDIR"] = temporary
                self.addCleanup(os.environ.pop, "TMPDIR", None)
                self.start()
                self.body("/")
                self.assertEqual(self.stop(how), 0)
                self.assertEqual(os.listdir(temporary), [])
                os.environ.pop("TMPDIR")

    def test_a_taken_port_says_so(self):
        result = self.ssss("--serve", str(self.port))
        self.assertEqual(result.returncode, 1)
        self.assertIn("--serve " + str(self.port + 1), result.stdout)

    def test_it_makes_no_directories_in_the_site(self):
        self.stop()
        shutil.rmtree(self.root / "site/source/blog")
        shutil.rmtree(self.root / "site/build", ignore_errors=True)
        before = set(self.root.rglob("*"))
        self.start()
        self.body("/")
        self.body("/sitemap.xml")
        self.assertEqual(set(self.root.rglob("*")), before)

    def test_a_suggested_port_can_be_used(self):
        self.assertEqual([another_port(port) for port in (8000, 65534, 65535, 80, 1023)], [8001, 65535, 8000, 8000, 8000])

    def test_it_goes_on_when_the_terminal_is_closed_if_it_was_started_so(self):
        self.stop()
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        self.addCleanup(signal.signal, signal.SIGHUP, signal.SIG_DFL)
        self.start()
        self.program.send_signal(signal.SIGHUP)
        self.body("/")

    def test_many_browsers_can_ask_at_once(self):
        connections = [socket.create_connection(("127.0.0.1", self.port), timeout=20) for _ in range(100)]
        started = time.perf_counter()
        for connection in connections:
            self.addCleanup(connection.close)
            connection.sendall(b"GET /.ssss/reload.js HTTP/1.1\r\nHost: localhost:" + str(self.port).encode() + b"\r\n\r\n")
        self.assertEqual({connection.recv(12) for connection in connections}, {b"HTTP/1.1 200"})
        self.assertLess(time.perf_counter() - started, 5)

    def test_it_shows_a_finished_site_and_does_nothing_else(self):
        for flag in ("--init", "--customize", "--convert-dates"):
            result = self.ssss("--serve", "0", flag)
            self.assertEqual((result.returncode, "--serve shows" in result.stderr), (2, True), flag)

    def test_a_fault_in_ssss_is_told_but_not_a_browser_that_leaves(self):
        for error, is_told in ((ConnectionResetError(), False), (KeyError("fault"), True)):
            with Server(0) as server, redirect_stderr(StringIO()) as told:
                try:
                    raise error
                except (OSError, KeyError):
                    server.handle_error(None, ("127.0.0.1", 1))
            self.assertEqual("KeyError" in told.getvalue(), is_told)

    def test_a_port_that_is_none_is_refused(self):
        for port in ("tea", "70000", "-1"):
            result = self.ssss("--serve=" + port)
            self.assertEqual(result.returncode, 2, port)
            self.assertIn(port + " is not a port. Choose a number from 0 to 65535", result.stderr)

    def test_a_warning_is_told_once(self):
        self.settings(site={"url": "https://example.com/below"})
        for text in ("a", "b"):
            listener = self.listen()
            self.page("tea.md", text)
            listener.frame()
            self.body("/")
        self.program.send_signal(signal.SIGINT)
        self.assertEqual(self.program.communicate(timeout=20)[0].count("example.com/below"), 1)

    def test_a_warning_that_is_there_from_the_start_is_told_once(self):
        self.stop()
        self.settings(site={"url": "https://example.com/below"})
        self.program = subprocess.Popen([sys.executable, "-m", "ssss", "--serve", "0"], cwd=self.root, text=True,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        told = self.told_until("http://localhost")
        self.port = int(re.search(r"http://localhost:(\d+)", told).group(1))
        self.body("/")
        self.program.send_signal(signal.SIGINT)
        self.assertEqual((told + self.program.communicate(timeout=20)[0]).count("example.com/below"), 1)


if __name__ == "__main__":
    unittest.main()
