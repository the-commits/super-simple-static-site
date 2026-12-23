# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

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
    """A browser without a window: its WebDriver session, and whether its system is dark."""
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
    with readable(), log.open("w") if log else nullcontext() as file, _session(name, binary, driver, file) as opened:
        yield opened


@contextmanager
def readable():
    """Tell what the browser or its driver did wrong in one line. HTTPError: the driver never answered."""
    try:
        yield
    except (WebDriverException, HTTPError) as error:
        raise ValueError(str(getattr(error, "msg", error))) from error


@contextmanager
def _session(name, binary, driver, log):
    if name == "opera" and binary and not driver:
        driver = _chromedriver(chromium_version(binary))
    if name in CHROMIUM:
        opened, dark = _chromium(*CHROMIUM[name], binary, driver, log), True
    elif name == "firefox":
        opened, dark = _firefox(binary, driver, log), True
    elif name == "android":
        opened, dark = _android(driver, log), True
    elif name == "safari":
        opened, dark = webdriver.Safari(), False
    else:
        with _ladybird(driver or "ladybird-driver", log) as address:
            opened = webdriver.Remote(address, options=_NoOptions())
            try:
                yield opened, False
            finally:
                opened.quit()
        return
    try:
        yield opened, dark
    finally:
        opened.quit()


def _chromium(browser, options, service, binary, driver, log):
    settings = options()
    settings.timeouts = TIMEOUTS
    settings.add_argument("--headless=new")
    if binary:
        settings.binary_location = binary

    def start():
        opened = browser(options=settings,
                         service=service(executable_path=driver, log_output=log, service_args=_verbose(log)))
        try:
            # The first tab belongs to the browser: Opera draws its start page there, and Edge may never finish loading it.
            opened.switch_to.new_window("tab")
            return _dark(opened)
        except (WebDriverException, HTTPError):
            opened.quit()
            raise

    try:
        return start()
    except (WebDriverException, HTTPError) as error:
        print("trying once more, the browser did not start:", getattr(error, "msg", error))
        return start()


def _android(driver, log):
    settings = webdriver.ChromeOptions()
    settings.enable_mobile(android_package=CHROME)
    service = webdriver.ChromeService(executable_path=driver or _chromedriver(chrome_version()), log_output=log,
                                      service_args=_verbose(log))
    return _dark(webdriver.Chrome(options=settings, service=service))


def _verbose(log):
    return ["--verbose"] if log else []


def _chromedriver(version):
    return SeleniumManager().binary_paths(["--browser", "chrome", "--browser-version", version])["driver_path"]


def _dark(chromium):
    chromium.execute_cdp_cmd("Emulation.setEmulatedMedia", DARK_CHROMIUM)
    return chromium


def _firefox(binary, driver, log):
    settings = webdriver.FirefoxOptions()
    settings.add_argument("-headless")
    settings.set_preference(*DARK_FIREFOX)
    if binary:
        settings.binary_location = binary
    return webdriver.Firefox(options=settings, service=webdriver.FirefoxService(executable_path=driver, log_output=log))


class _NoOptions(ArgOptions):
    @property
    def default_capabilities(self):
        return {}


@contextmanager
def _ladybird(driver, log, seconds=15):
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
    while True:
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=1).close()
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.2)
