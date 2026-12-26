// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

(() => {
  const { page, version: versionOfPage } = document.currentScript.dataset;
  document.currentScript.remove();
  let version = versionOfPage;

  const isSamePage = async () => {
    const answer = await fetch(location.href);
    return (await answer.text()).includes(`data-page="${page}"`);
  };

  const showNewStyles = () => {
    for (const old of document.querySelectorAll('link[rel~="stylesheet"]:not([data-replaced])')) {
      const address = new URL(old.href);
      if (address.origin !== location.origin) continue;
      address.searchParams.set("ssss", version);
      const fresh = old.cloneNode();
      fresh.href = address;
      for (const end of ["load", "error"]) fresh.addEventListener(end, () => old.remove());
      old.dataset.replaced = "";
      old.after(fresh);
    }
  };

  const showChange = async ({ data }) => {
    const [what, current] = data.split(" ");
    version = current;
    if (what === "styles" && await isSamePage().catch(() => false)) showNewStyles();
    else location.reload();
  };

  const listenWhenStarted = () => fetch(`${location.origin}/.ssss/reload.js`).then(listen, waitUntilStarted);
  const waitUntilStarted = () => setTimeout(listenWhenStarted, 1000);

  const listen = () => {
    const changes = new WebSocket(`ws://${location.host}/.ssss/changes?${version}`);
    changes.addEventListener("message", showChange);
    changes.addEventListener("close", waitUntilStarted);
  };

  listen();
})();
