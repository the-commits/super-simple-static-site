# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Start browsers and control them with Selenium.

Where it is possible, the browser is told that the system is dark. Then a page that follows the system looks different from one
that is always light.
"""

import socket
import subprocess
import time
from contextlib import contextmanager, nullcontext

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.options import ArgOptions
from selenium.webdriver.common.selenium_manager import SeleniumManager
from urllib3.exceptions import HTTPError

from browsers.android import CHROME, chrome_version
from browsers.chromium import chromium_version

CHROMIUM = {"chrome": (webdriver.Chrome, webdriver.ChromeOptions, webdriver.ChromeService),
            "opera": (webdriver.Chrome, webdriver.ChromeOptions, webdriver.ChromeService),
            "edge": (webdriver.Edge, webdriver.EdgeOptions, webdriver.EdgeService)}
DARK_FIREFOX = ("layout.css.prefers-color-scheme.content-override", 0)
TIMEOUTS = {"pageLoad": 20000}
DARK_CHROMIUM = {"features": [{"name": "prefers-color-scheme", "value": "dark"}]}


@contextmanager
def session(name, binary=None, driver=None, log=None):
    """Open a browser as long as a ``with`` block runs.

    Args:
        name: The browser: a key of ``CHROMIUM``, or ``android``, ``firefox``, ``ladybird`` or ``safari``.
        binary: The program of the browser. ``None`` lets Selenium find it, but it would start Chrome for ``opera``. It
            isn't used for ``android``, ``ladybird`` and ``safari``.
        driver: The WebDriver program. ``None`` lets Selenium find or download it, and runs ``ladybird-driver`` for
            ``ladybird``. It isn't used for ``safari``.
        log: The file for what the driver says, as a ``Path``, or ``None``. It isn't used for ``safari``.

    Yields:
        The browser, and whether it says that the system is dark.

    Raises:
        ValueError: If the browser can't be started, or if something fails in it during the block.
        OSError: If a program is missing, or the log can't be written.
        subprocess.CalledProcessError: If the Android device can't be used.
    """
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
    with readable(), log.open("w") if log else nullcontext() as file, _session(name, binary, driver, file) as opened:
        yield opened


@contextmanager
def readable():
    """Make errors from the browser short, for the one who runs the script. It is used with ``with``.

    Yields:
        Nothing.

    Raises:
        ValueError: If Selenium raises an error, or if the driver doesn't answer. It has the message without the rest.
    """
    try:
        yield
    except (WebDriverException, HTTPError) as error:
        raise ValueError(str(getattr(error, "msg", error))) from error


@contextmanager
def _session(name, binary, driver, log):
    """Open a browser, and close it after the ``with`` block. Ladybird also needs its driver to be started first.

    Args:
        name: The browser.
        binary: The program of the browser, or ``None``.
        driver: The WebDriver program, or ``None``.
        log: The open file for what the driver says, or ``None``.

    Yields:
        The browser, and whether it says that the system is dark.
    """
    with _ladybird(driver or "ladybird-driver", log) if name == "ladybird" else nullcontext() as address:
        opened, dark = _start(name, binary, driver, log, address)
        try:
            yield opened, dark
        finally:
            opened.quit()


def _start(name, binary, driver, log, address):
    """Start a browser in the way that it needs.

    Args:
        name: The browser.
        binary: The program of the browser, or ``None``.
        driver: The WebDriver program, or ``None``. For Opera, the one for the same Chromium is found then, if ``binary`` is
            given.
        log: The open file for what the driver says, or ``None``.
        address: The address of the driver of Ladybird. ``None`` for all others.

    Returns:
        The browser, and whether it says that the system is dark. Safari and Ladybird can't be told to say it.
    """
    if name == "ladybird":
        return webdriver.Remote(address, options=_NoOptions()), False
    if name == "safari":
        return webdriver.Safari(), False
    if name == "firefox":
        return _firefox(binary, driver, log), True
    if name == "android":
        return _android(driver, log), True
    if name == "opera" and binary and not driver:
        driver = _chromedriver(chromium_version(binary))
    return _chromium(*CHROMIUM[name], binary, driver, log), True


def _chromium(browser, options, service, binary, driver, log):
    """Start a browser that is built on Chromium, without a window.

    It gets a second try, because such a browser sometimes doesn't start.

    Args:
        browser: The class of the browser in Selenium.
        options: The class of its options.
        service: The class of its driver.
        binary: The program of the browser, or ``None``.
        driver: The WebDriver program, or ``None``.
        log: The open file for what the driver says, or ``None``.

    Returns:
        The browser, which says that the system is dark.
    """
    settings = options()
    settings.timeouts = TIMEOUTS
    settings.add_argument("--headless=new")
    if binary:
        settings.binary_location = binary

    def start():
        """Try to start the browser. If it fails after the start, the browser is closed.

        Returns:
            The browser, which says that the system is dark.
        """
        opened = browser(options=settings,
                         service=service(executable_path=driver, log_output=log, service_args=_verbose(log)))
        try:
            _leave_the_start_page(opened)
            return _dark(opened)
        except (WebDriverException, HTTPError):
            opened.quit()
            raise

    try:
        return start()
    except (WebDriverException, HTTPError) as error:
        print("trying once more, the browser did not start:", getattr(error, "msg", error))
        return start()


def _leave_the_start_page(opened):
    """Open a tab of its own for the check.

    The first tab belongs to the browser. Opera draws its start page there, and Edge may never finish loading it.

    Args:
        opened: The browser.
    """
    opened.switch_to.new_window("tab")


def _android(driver, log):
    """Start Chrome on an Android device.

    Args:
        driver: The WebDriver program. ``None`` finds the one for the version on the device.
        log: The open file for what the driver says, or ``None``.

    Returns:
        The browser, which says that the system is dark.
    """
    settings = webdriver.ChromeOptions()
    settings.enable_mobile(android_package=CHROME)
    service = webdriver.ChromeService(executable_path=driver or _chromedriver(chrome_version()), log_output=log,
                                      service_args=_verbose(log))
    return _dark(webdriver.Chrome(options=settings, service=service))


def _verbose(log):
    """Choose how much the driver says.

    Args:
        log: The open file for it, or ``None``.

    Returns:
        The flags for the driver. It only tells everything if there is a file for it.

    Example:
        >>> _verbose(None)
        []
    """
    return ["--verbose"] if log else []


def _chromedriver(version):
    """Find the driver for a version of Chromium. It is downloaded if it isn't here.

    Args:
        version: The first number of the version, as text.

    Returns:
        The path of the driver.
    """
    return SeleniumManager().binary_paths(["--browser", "chrome", "--browser-version", version])["driver_path"]


def _dark(chromium):
    """Make a browser say that the system is dark.

    Args:
        chromium: The browser. It must be built on Chromium.

    Returns:
        The same browser.
    """
    chromium.execute_cdp_cmd("Emulation.setEmulatedMedia", DARK_CHROMIUM)
    return chromium


def _firefox(binary, driver, log):
    """Start Firefox, without a window. It says that the system is dark.

    Args:
        binary: The program of the browser, or ``None``.
        driver: The WebDriver program, or ``None``.
        log: The open file for what the driver says, or ``None``.

    Returns:
        The browser.
    """
    settings = webdriver.FirefoxOptions()
    settings.add_argument("-headless")
    settings.set_preference(*DARK_FIREFOX)
    if binary:
        settings.binary_location = binary
    return webdriver.Firefox(options=settings, service=webdriver.FirefoxService(executable_path=driver, log_output=log))


class _NoOptions(ArgOptions):
    """Options for a browser that Selenium has no class for."""

    @property
    def default_capabilities(self):
        """Ask for nothing special, not even a certain browser.

        Returns:
            An empty dict.
        """
        return {}


@contextmanager
def _ladybird(driver, log, seconds=15):
    """Run the driver of Ladybird as long as a ``with`` block runs. Selenium can't start it by itself.

    Args:
        driver: The program, as a name or a path.
        log: The open file for what it says, or ``None``.
        seconds: How long to wait for it to answer.

    Yields:
        The address of the driver.

    Raises:
        OSError: If the program is missing, or doesn't answer in time.
    """
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    process = subprocess.Popen([driver, "--headless", "--port", str(port)],
                               stdout=log or subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        _wait_for(port, time.monotonic() + seconds)
        yield "http://127.0.0.1:" + str(port)
    finally:
        process.terminate()
        process.wait()


def _wait_for(port, deadline):
    """Wait until a program on this computer answers at a port.

    Args:
        port: The number of the port.
        deadline: When to give up, in the time of ``time.monotonic``.

    Returns:
        Nothing.

    Raises:
        OSError: If nothing answers before the deadline.
    """
    while True:
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=1).close()
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.2)
