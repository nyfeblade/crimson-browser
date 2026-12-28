// Only the title is updated. The counter and star live outside page JavaScript.
const originalTitle = document.title || "Example Domain";
let visits = 0;
let starred = false;

function updateTitle() {
  const prefix = starred ? "Starred | " : "";
  document.title = prefix + "Visit " + visits + " | " + originalTitle;
}

browser.runtime.onMessage.addListener(function (message) {
  if (message.type !== "toggle-star") return;
  starred = !starred;
  updateTitle();
  return { starred: starred };
});

browser.runtime.sendMessage({ type: "visit" }).then(function (reply) {
  visits = reply.visits;
  updateTitle();
});
