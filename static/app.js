// J.A.R.V.I.S. veb interfeysi
const $ = (id) => document.getElementById(id);
const chat = $("chat"), input = $("input"), form = $("form"), micBtn = $("mic"), sendBtn = $("send");
const reactor = $("reactor"), reactorWrap = document.querySelector(".reactor-wrap");
const statusEl = $("status"), statusDot = $("status-dot"), suggestions = $("suggestions");

const ACTION_NAMES = {
  get_datetime: "🕒 vaqt", open_website: "🌐 sayt", youtube_search: "▶ YouTube",
  open_app: "🖥 dastur", system_status: "📊 tizim", save_note: "📝 eslatma",
  read_notes: "📖 eslatmalar", web_search: "🔎 internet",
};

let sessionId = localStorage.getItem("jarvis_session") || newSessionId();
let voiceOn = localStorage.getItem("jarvis_voice") !== "off";
let busy = false;
let audio = null;

function newSessionId() {
  const id = crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2);
  localStorage.setItem("jarvis_session", id);
  return id;
}

// ---------- Soat ----------
function tick() { $("clock").textContent = new Date().toLocaleTimeString("uz-UZ", { hour: "2-digit", minute: "2-digit" }); }
tick(); setInterval(tick, 10000);

// ---------- Holat ----------
function setState(state) {
  reactor.classList.remove("thinking", "speaking", "listening");
  statusDot.classList.remove("busy", "listen");
  const map = {
    idle: "Tayyor", thinking: "O'ylayapman...", speaking: "Gapiryapman...", listening: "Eshityapman...",
  };
  statusEl.textContent = map[state] || state;
  if (state !== "idle") reactor.classList.add(state);
  if (state === "thinking" || state === "speaking") statusDot.classList.add("busy");
  if (state === "listening") statusDot.classList.add("listen");
}

// ---------- Xabarlar ----------
function escapeHtml(s) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function formatText(s) {
  return escapeHtml(s)
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
}

function addMessage(role, text, actions = [], links = [], provider = "") {
  reactorWrap.classList.add("compact");
  suggestions.style.display = "none";
  const el = document.createElement("div");
  el.className = `msg ${role}`;
  const who = role === "user" ? "SIZ" : provider ? `JARVIS · ${escapeHtml(provider)}` : "JARVIS";
  el.innerHTML = `<div class="who">${who}</div><div class="bubble">${formatText(text)}</div>`;
  if (actions.length) {
    const box = document.createElement("div");
    box.className = "actions";
    [...new Set(actions)].forEach((a) => {
      const t = document.createElement("span");
      t.className = "action-tag";
      t.textContent = ACTION_NAMES[a] || a;
      box.appendChild(t);
    });
    el.appendChild(box);
  }
  if (links.length) {
    const box = document.createElement("div");
    box.className = "links";
    links.forEach((l) => {
      if (!/^https?:\/\//i.test(l.url)) return;
      const a = document.createElement("a");
      a.className = "link-btn";
      a.href = l.url; a.target = "_blank"; a.rel = "noopener";
      a.textContent = l.title;
      box.appendChild(a);
    });
    el.appendChild(box);
  }
  chat.appendChild(el);
  el.scrollIntoView({ behavior: "smooth", block: "end" });
  return el;
}

function addTyping() {
  const el = document.createElement("div");
  el.className = "msg bot typing";
  el.innerHTML = `<div class="who">JARVIS</div><div class="bubble"><span></span><span></span><span></span></div>`;
  chat.appendChild(el);
  el.scrollIntoView({ behavior: "smooth", block: "end" });
  return el;
}

// ---------- Yuborish ----------
async function send(text) {
  text = text.trim();
  if (!text || busy) return;
  busy = true; sendBtn.disabled = true;
  stopAudio();
  addMessage("user", text);
  input.value = "";
  setState("thinking");
  const typing = addTyping();
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, message: text }),
    });
    const data = await res.json().catch(() => ({}));
    typing.remove();
    if (!res.ok) {
      const msg = typeof data.detail === "string" ? data.detail : `Server xatosi (${res.status})`;
      addMessage("bot error", "⚠ " + msg);
      setState("idle");
    } else {
      addMessage("bot", data.answer, data.actions || [], data.links || [], data.provider || "");
      if (voiceOn) await speak(data.answer); else setState("idle");
    }
  } catch (e) {
    typing.remove();
    addMessage("bot error", "⚠ Serverga ulanib bo'lmadi. server.py ishlayaptimi?");
    setState("idle");
  } finally {
    busy = false; sendBtn.disabled = false;
    input.focus();
  }
}

form.addEventListener("submit", (e) => { e.preventDefault(); send(input.value); });
document.querySelectorAll(".sugg").forEach((b) => b.addEventListener("click", () => send(b.textContent)));

// ---------- Ovoz chiqarish (server: edge-tts, o'zbekcha) ----------
function cleanForSpeech(s) {
  return s.replace(/https?:\/\/\S+/g, "").replace(/[*_#`>\[\]]/g, "").trim();
}
function stopAudio() {
  if (audio) { audio.pause(); audio = null; }
}
async function speak(text) {
  const clean = cleanForSpeech(text).slice(0, 3000);
  if (!clean) { setState("idle"); return; }
  try {
    setState("speaking");
    const res = await fetch("/api/tts", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: clean }),
    });
    if (!res.ok) throw new Error("tts");
    const url = URL.createObjectURL(await res.blob());
    audio = new Audio(url);
    await new Promise((resolve) => {
      audio.onended = audio.onerror = audio.onpause = resolve;
      audio.play().catch(resolve);
    });
    URL.revokeObjectURL(url);
  } catch {
    /* ovoz chiqmasa ham matn ko'rinib turadi */
  } finally {
    audio = null;
    setState("idle");
  }
}

function updateVoiceBtn() { $("voice-toggle").textContent = voiceOn ? "🔊 Ovoz: yoqilgan" : "🔇 Ovoz: o'chiq"; }
$("voice-toggle").addEventListener("click", () => {
  voiceOn = !voiceOn;
  localStorage.setItem("jarvis_voice", voiceOn ? "on" : "off");
  if (!voiceOn) stopAudio();
  updateVoiceBtn();
});
updateVoiceBtn();

// ---------- Yangi suhbat ----------
$("reset").addEventListener("click", async () => {
  stopAudio();
  await fetch("/api/reset", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ session_id: sessionId }),
  }).catch(() => {});
  sessionId = newSessionId();
  chat.innerHTML = "";
  reactorWrap.classList.remove("compact");
  suggestions.style.display = "";
  setState("idle");
});

// ---------- Mikrofon (brauzerning Web Speech API) ----------
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let recog = null, listening = false;

if (!SR) {
  micBtn.title = "Bu brauzer ovozni tanimaydi. Chrome yoki Edge'dan foydalaning.";
  micBtn.disabled = true;
} else {
  recog = new SR();
  recog.lang = "uz-UZ";
  recog.interimResults = true;
  recog.continuous = false;

  recog.onresult = (e) => {
    let text = "";
    for (const r of e.results) text += r[0].transcript;
    input.value = text;
    if (e.results[e.results.length - 1].isFinal) {
      recog.stop();
      send(text);
    }
  };
  recog.onend = () => {
    listening = false; micBtn.classList.remove("on");
    if (!busy && !audio) setState("idle");
  };
  recog.onerror = (e) => {
    if (e.error === "not-allowed") addMessage("bot error", "⚠ Mikrofonga ruxsat berilmadi. Brauzer sozlamalarida ruxsat bering.");
  };

  micBtn.addEventListener("click", () => {
    if (listening) { recog.stop(); return; }
    stopAudio();
    listening = true; micBtn.classList.add("on");
    setState("listening");
    try { recog.start(); } catch { /* allaqachon ishlayapti */ }
  });
}

// Bo'sh joy + Ctrl = mikrofon
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.code === "Space") { e.preventDefault(); micBtn.click(); }
});

// Internetdagi saytda kompyuterni boshqaradigan tayyor savollarni yashiramiz
fetch("/api/config").then((r) => r.json()).then((cfg) => {
  if (cfg.public) document.querySelectorAll(".sugg[data-local]").forEach((b) => b.remove());
}).catch(() => {});

input.focus();
