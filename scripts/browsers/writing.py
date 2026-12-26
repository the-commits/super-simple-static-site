# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Someone who writes in a site while it is shown with ``ssss --serve``."""

import re
import subprocess
import sys

PAGE = "site/source/long.md"
STYLES = "site/source/static/css/theme.css"
LONG = "\n\n".join("Paragraph " + str(number) for number in range(200))
PLACE = 700


class Writer:
    """Makes a new site, and shows it as long as a ``with`` block runs.

    Attributes:
        port: Where the site is shown.
    """

    def __init__(self, directory):
        """Make the site, with a long page.

        Args:
            directory: An empty directory, as a ``Path``.
        """
        self.__directory = directory
        self.port = 0
        self.__ssss("--scaffold").communicate()
        self.save(PAGE, "# Long\n\n" + LONG)
        self.start()

    def __enter__(self):
        """Give the writer to the ``with`` block.

        Returns:
            The writer.
        """
        return self

    def __exit__(self, *error):
        """Stop showing the site.

        Args:
            *error: The error that ended the block, if any.
        """
        self.stop()

    def __ssss(self, *flags):
        """Start ssss in the site.

        Args:
            *flags: The flags.

        Returns:
            The process.
        """
        return subprocess.Popen([sys.executable, "-m", "ssss", *flags], cwd=self.__directory, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)

    def start(self):
        """Show the site, at the same port as before if it has been shown.

        Raises:
            ValueError: If it can't be shown.
        """
        self.__program = self.__ssss("--serve", str(self.port))
        told = self.__program.stdout.readline()
        found = re.search(r"http://localhost:(\d+)", told)
        if not found:
            raise ValueError("ssss --serve said: " + told)
        self.port = int(found.group(1))

    def stop(self):
        """Stop showing the site."""
        self.__program.terminate()
        self.__program.communicate()

    def save(self, name, text):
        """Save a file.

        Args:
            name: Its path in the site.
            text: What to write.
        """
        (self.__directory / name).write_text(text, encoding="utf-8")

    def add(self, name, text):
        """Add a text last in a file.

        Args:
            name: Its path in the site.
            text: What to add.
        """
        self.save(name, (self.__directory / name).read_text(encoding="utf-8") + text)


def steps(writer, browser):
    """List what is done, and how to see it in the browser.

    Args:
        writer: The ``Writer``.
        browser: The browser, from Selenium.

    Yields:
        What the step is called, a function that does it, and a function that tells if the browser shows it.
    """
    def ask(script):
        return browser.execute_script("return " + script)

    def shows(text):
        return lambda: text in (ask("document.readyState == 'complete' && document.body.innerText") or "")

    def restart():
        writer.stop()
        writer.add(PAGE, "\n\nWritten meanwhile")
        writer.start()

    yield "a page is opened", lambda: browser.get("http://localhost:" + str(writer.port) + "/long.html"), shows("Paragraph 0")
    browser.execute_script("window.scrollTo(0, " + str(PLACE) + "); window.isTheSame = true")
    yield "a saved text", lambda: writer.add(PAGE, "\n\nOne more"), shows("One more")
    yield "the page is where it was", lambda: None, lambda: abs(ask("window.scrollY") - PLACE) < 2
    browser.execute_script("window.isTheSame = true")
    yield ("a saved stylesheet", lambda: writer.add(STYLES, "\nh1 { letter-spacing: 7px }\n"),
           lambda: ask("getComputedStyle(document.querySelector('h1')).letterSpacing") == "7px")
    yield "without a reload", lambda: None, lambda: ask("window.isTheSame") is True
    yield "a mistake", lambda: writer.save(PAGE, "# Long\n\n{{ 1 / 0 }}\n"), shows("long.md")
    yield "a corrected mistake", lambda: writer.save(PAGE, "# Long\n\n" + LONG + "\n\nCorrected"), shows("Corrected")
    yield "ssss is started again", restart, shows("Written meanwhile")
