// The content script runs on an HTTPS page and may not call the local HTTP backend directly,
// so it asks this service worker to do the request.
const BACKEND = "http://127.0.0.1:5057";

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg && msg.type === "predict") {
    fetch(`${BACKEND}/predict?change=${encodeURIComponent(msg.change)}`)
      .then(async (r) => ({ status: r.status, body: await r.json() }))
      .then(sendResponse)
      .catch((e) => sendResponse({ status: 0, body: { error: "Backend not reachable (" + e.message + "). Start it with: python server.py" } }));
    return true; // keep the channel open for the async response
  }
});
