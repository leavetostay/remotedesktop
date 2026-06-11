const form = document.querySelector("#connectForm");
const codeInput = document.querySelector("#codeInput");
const fullscreenBtn = document.querySelector("#fullscreenBtn");
const disconnectBtn = document.querySelector("#disconnectBtn");
const fpsSelect = document.querySelector("#fpsSelect");
const scaleSelect = document.querySelector("#scaleSelect");
const statusEl = document.querySelector("#status");
const canvas = document.querySelector("#screen");
const emptyState = document.querySelector("#emptyState");
const ctx = canvas.getContext("2d");

let ws = null;
let sourceWidth = 1;
let sourceHeight = 1;
let pointerDown = false;

function wsBase() {
  const protocol = location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${location.host}`;
}

function setStatus(text) {
  statusEl.textContent = text;
}

function setConnected(connected) {
  fullscreenBtn.disabled = !connected;
  disconnectBtn.disabled = !connected;
  form.querySelector("button[type='submit']").disabled = connected;
  emptyState.classList.toggle("hidden", connected);
  if (!connected) exitFullscreen();
  if (connected) canvas.focus();
}

function fullscreenTarget() {
  return document.querySelector(".stage");
}

function isFullscreen() {
  return document.fullscreenElement === fullscreenTarget();
}

async function toggleFullscreen() {
  const target = fullscreenTarget();
  if (!target) return;
  try {
    if (isFullscreen()) {
      await document.exitFullscreen();
    } else {
      await target.requestFullscreen();
      canvas.focus();
    }
  } catch (error) {
    setStatus(`全屏失败: ${error.message}`);
  }
}

async function exitFullscreen() {
  if (document.fullscreenElement) {
    try {
      await document.exitFullscreen();
    } catch (error) {
      setStatus(`退出全屏失败: ${error.message}`);
    }
  }
}

function syncFullscreenButton() {
  fullscreenBtn.textContent = isFullscreen() ? "退出全屏" : "全屏";
  if (isFullscreen()) canvas.focus();
}

function send(payload) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(payload));
  }
}

function sendQuality() {
  send({
    type: "quality",
    fps: Number(fpsSelect.value),
    scale: Number(scaleSelect.value),
    jpegQuality: Number(scaleSelect.value) === 1 ? 70 : 55,
  });
}

function canvasPoint(event) {
  const rect = canvas.getBoundingClientRect();
  const canvasRatio = sourceWidth / sourceHeight;
  const rectRatio = rect.width / rect.height;
  let drawWidth = rect.width;
  let drawHeight = rect.height;
  let offsetX = 0;
  let offsetY = 0;

  if (rectRatio > canvasRatio) {
    drawWidth = rect.height * canvasRatio;
    offsetX = (rect.width - drawWidth) / 2;
  } else {
    drawHeight = rect.width / canvasRatio;
    offsetY = (rect.height - drawHeight) / 2;
  }

  const x = (event.clientX - rect.left - offsetX) / drawWidth;
  const y = (event.clientY - rect.top - offsetY) / drawHeight;
  return {
    x: Math.max(0, Math.min(1, x)),
    y: Math.max(0, Math.min(1, y)),
  };
}

function buttonName(button) {
  if (button === 1) return "middle";
  if (button === 2) return "right";
  return "left";
}

function connect(code) {
  if (ws) ws.close();
  ws = new WebSocket(`${wsBase()}/ws/viewer/${code}`);
  setStatus("正在连接...");

  ws.addEventListener("open", sendQuality);
  ws.addEventListener("message", async (event) => {
    const payload = JSON.parse(event.data);
    if (payload.type === "connected") {
      setStatus(`已连接 ${payload.code}`);
      setConnected(true);
      return;
    }
    if (payload.type === "frame") {
      sourceWidth = payload.sourceWidth || sourceWidth;
      sourceHeight = payload.sourceHeight || sourceHeight;
      const img = new Image();
      img.src = `data:image/jpeg;base64,${payload.image}`;
      await img.decode();
      canvas.width = img.width;
      canvas.height = img.height;
      ctx.drawImage(img, 0, 0);
      return;
    }
    if (payload.type === "error") setStatus(payload.message);
    if (payload.type === "status") setStatus(payload.message);
    if (payload.type === "disconnected" || payload.type === "agent_offline") {
      setStatus(payload.type === "agent_offline" ? "被控端离线" : "已断开");
      setConnected(false);
    }
  });

  ws.addEventListener("close", () => {
    setConnected(false);
    if (!statusEl.textContent.includes("离线")) setStatus("连接已关闭");
  });
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const code = codeInput.value.trim();
  if (/^\d{6}$/.test(code)) connect(code);
  else setStatus("请输入 6 位连接码");
});

disconnectBtn.addEventListener("click", () => {
  send({ type: "disconnect" });
  if (ws) ws.close();
});

fullscreenBtn.addEventListener("click", toggleFullscreen);
document.addEventListener("fullscreenchange", syncFullscreenButton);

fpsSelect.addEventListener("change", sendQuality);
scaleSelect.addEventListener("change", sendQuality);

canvas.addEventListener("contextmenu", (event) => event.preventDefault());
canvas.addEventListener("dblclick", () => {
  if (!fullscreenBtn.disabled) toggleFullscreen();
});
canvas.addEventListener("mousedown", (event) => {
  pointerDown = true;
  canvas.focus();
  send({ type: "input", event: "mouse_down", ...canvasPoint(event), button: buttonName(event.button) });
});
window.addEventListener("mouseup", (event) => {
  if (!pointerDown) return;
  pointerDown = false;
  send({ type: "input", event: "mouse_up", ...canvasPoint(event), button: buttonName(event.button) });
});
canvas.addEventListener("mousemove", (event) => {
  if (pointerDown) send({ type: "input", event: "move", ...canvasPoint(event) });
});
canvas.addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    send({ type: "input", event: "scroll", dy: event.deltaY > 0 ? -5 : 5 });
  },
  { passive: false },
);
canvas.addEventListener("keydown", (event) => {
  if (event.ctrlKey && event.altKey && event.key.toLowerCase() === "f") {
    event.preventDefault();
    event.stopPropagation();
    if (!fullscreenBtn.disabled) toggleFullscreen();
    return;
  }
  event.preventDefault();
  send({ type: "input", event: "key", key: event.key });
});

document.addEventListener("keydown", (event) => {
  if (event.ctrlKey && event.altKey && event.key.toLowerCase() === "f") {
    event.preventDefault();
    if (!fullscreenBtn.disabled) toggleFullscreen();
  }
});
