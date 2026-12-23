# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import socket
import subprocess
import time
from contextlib import contextmanager

from selenium import webdriver
from selenium.webdriver.common.options import ArgOptions
from selenium.webdriver.common.selenium_manager import SeleniumManager

from browsers.android import CHROME, chrome_version
from browsers.chromium import chromium_version

CHROMIUM = {"chrome": (webdriver.Chrome, webdriver.ChromeOptions, webdriver.ChromeService),
            "opera": (webdriver.Chrome, webdriver.ChromeOptions, webdriver.ChromeService),
            "edge": (webdriver.Edge, webdriver.EdgeOptions, webdriver.EdgeService)}
DARK_FIREFOX = ("layout.css.prefers-color-scheme.content-override", 0)
DARK_CHROMIUM = {"features": [{"name": "prefers-color-scheme", "value": "dark"}]}


@contextmanager
def session(name, binary=None, driver=None):
    """A browser without a window: its WebDriver session, and whether its system is dark."""
    if name == "opera" and binary and not driver:
        driver = _chromedriver(chromium_version(binary))
    if name in CHROMIUM:
        opened, dark = _chromium(*CHROMIUM[name], binary, driver), True
    elif name == "firefox":
        opened, dark = _firefox(binary, driver), True
    elif name == "android":
        opened, dark = _android(driver), True
    elif name == "safari":
        opened, dark = webdriver.Safari(), False
    else:
        with _ladybird(driver or "ladybird-driver") as address:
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


def _chromium(browser, options, service, binary, driver):
    settings = options()
    settings.add_argument("--headless=new")
    if binary:
        settings.binary_location = binary
    return _dark(browser(options=settings, service=service(executable_path=driver)))


def _android(driver):
    settings = webdriver.ChromeOptions()
    settings.enable_mobile(android_package=CHROME)
    service = webdriver.ChromeService(executable_path=driver or _chromedriver(chrome_version()))
    return _dark(webdriver.Chrome(options=settings, service=service))


def _chromedriver(version):
    return SeleniumManager().binary_paths(["--browser", "chrome", "--browser-version", version])["driver_path"]


def _dark(chromium):
    chromium.execute_cdp_cmd("Emulation.setEmulatedMedia", DARK_CHROMIUM)
    return chromium


def _firefox(binary, driver):
    settings = webdriver.FirefoxOptions()
    settings.add_argument("-headless")
    settings.set_preference(*DARK_FIREFOX)
    if binary:
        settings.binary_location = binary
    return webdriver.Firefox(options=settings, service=webdriver.FirefoxService(executable_path=driver))


class _NoOptions(ArgOptions):
    @property
    def default_capabilities(self):
        return {}


@contextmanager
def _ladybird(driver, seconds=15):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    process = subprocess.Popen([driver, "--headless", "--port", str(port)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        _wait_for(port, time.monotonic() + seconds)
        yield f"http://127.0.0.1:{port}"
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
