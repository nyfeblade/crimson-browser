// Keep the visit count in this extension's own local storage.
browser.runtime.onMessage.addListener(async function (message) {
  if (message.type !== "visit") return;
  const saved = await browser.storage.local.get({ visits: 0 });
  const visits = saved.visits + 1;
  await browser.storage.local.set({ visits: visits });
  return { visits: visits };
});

// The click grants access to this tab. Never inspect or query other tabs.
browser.action.onClicked.addListener(function (tab) {
  browser.tabs.sendMessage(tab.id, { type: "toggle-star" });
});
