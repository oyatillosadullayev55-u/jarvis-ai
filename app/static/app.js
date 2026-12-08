// J.A.R.V.I.S. veb interfeysi
const $ = (id) => document.getElementById(id);
const chat = $("chat"), input = $("input"), form = $("form"), micBtn = $("mic"), sendBtn = $("send");
const reactor = $("reactor"), reactorWrap = document.querySelector(".reactor-wrap");
const statusEl = $("status"), statusDot = $("status-dot"), suggestions = $("suggestions");

let ACTION_NAMES = { web_search: "🔎 internet" };  // serverdan to'ldiriladi (/api/config)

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
// Foydalanuvchi matni: faqat xavfsiz qilinadi, qatorlar saqlanadi
function formatText(s) {
  return escapeHtml(s);
}

// Jarvis javobi: kichik va xavfsiz Markdown (avval hammasi escape qilinadi, keyin teglar qo'yiladi)
function inlineMd(s) {
  return s
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/(^|[^*])\*([^*\s][^*]*?)\*(?!\*)/g, "$1<i>$2</i>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
}

function renderMarkdown(src) {
  const lines = escapeHtml(src).split("\n");
  const out = [];
  let para = [], list = null, code = null;
  const flushPara = () => { if (para.length) { out.push(`<p>${inlineMd(para.join("<br>"))}</p>`); para = []; } };
  const flushList = () => { if (list) { out.push(`<${list.tag}>${list.items.map((i) => `<li>${inlineMd(i)}</li>`).join("")}</${list.tag}>`); list = null; } };
  for (const line of lines) {
    if (code !== null) {
      if (/^\s*```/.test(line)) { out.push(`<pre><code>${code.join("\n")}</code></pre>`); code = null; }
      else code.push(line);
      continue;
    }
    if (/^\s*```/.test(line)) { flushPara(); flushList(); code = []; continue; }
    const h = line.match(/^\s*(#{1,4})\s+(.*)$/);
    const ul = line.match(/^\s*[-*•]\s+(.*)$/);
    const ol = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (h) { flushPara(); flushList(); out.push(`<h4>${inlineMd(h[2])}</h4>`); }
    else if (ul || ol) {
      flushPara();
      const tag = ul ? "ul" : "ol";
      if (!list || list.tag !== tag) { flushList(); list = { tag, items: [] }; }
      list.items.push((ul || ol)[1]);
    } else if (!line.trim()) { flushPara(); flushList(); }
    else { flushList(); para.push(line); }
  }
  if (code !== null) out.push(`<pre><code>${code.join("\n")}</code></pre>`);  // oqim hali tugamagan
  flushPara(); flushList();
  return out.join("");
}

function renderExtras(el, actions = [], links = [], provider = "", images = []) {
  el.querySelectorAll(".actions, .links, .gen-images, .msg-tools").forEach((x) => x.remove());
  if (images.length) {
    const box = document.createElement("div");
    box.className = "gen-images";
    images.forEach((im) => {
      if (!/^https:\/\//i.test(im.url)) return;
      const a = document.createElement("a");
      a.href = im.url; a.target = "_blank"; a.rel = "noopener";
      const img = document.createElement("img");
      img.src = im.url; img.alt = im.alt || "Jarvis chizgan rasm"; img.loading = "lazy";
      img.onerror = () => { a.replaceWith(Object.assign(document.createElement("div"), { className: "img-fail", textContent: "⚠ Rasm yuklanmadi" })); };
      a.appendChild(img);
      box.appendChild(a);
    });
    el.appendChild(box);
  }
  if (provider) el.querySelector(".who").textContent = `JARVIS · ${provider}`;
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
}

function addCopyButton(el, getText) {
  const tools = document.createElement("div");
  tools.className = "msg-tools";
  const btn = document.createElement("button");
  btn.type = "button"; btn.className = "copy-btn"; btn.textContent = "⧉ Nusxalash";
  btn.onclick = async () => {
    try { await navigator.clipboard.writeText(getText()); btn.textContent = "✓ Nusxalandi"; }
    catch { btn.textContent = "✗ Bo'lmadi"; }
    setTimeout(() => { btn.textContent = "⧉ Nusxalash"; }, 1500);
  };
  tools.appendChild(btn);
  el.appendChild(tools);
}

function addMessage(role, text, actions = [], links = [], provider = "", animate = true, files = []) {
  reactorWrap.classList.add("compact");
  suggestions.style.display = "none";
  const el = document.createElement("div");
  el.className = `msg ${role}`;
  if (!animate) el.style.animation = "none";
  const body = role === "user" ? formatText(text) : renderMarkdown(text);
  el.innerHTML = `<div class="who">${role === "user" ? "SIZ" : "JARVIS"}</div><div class="bubble${role === "user" ? "" : " md"}">${body}</div>`;
  if (role !== "user") {
    renderExtras(el, actions, links, provider);
    if (!role.includes("error") && text) addCopyButton(el, () => text);
  } else if (files.length) {
    const box = document.createElement("div");
    box.className = "sent-files";
    files.forEach((f) => {
      if (f.preview) {
        const img = document.createElement("img"); img.src = f.preview; img.alt = f.name; box.appendChild(img);
      } else {
        box.appendChild(Object.assign(document.createElement("span"), { className: "file-chip", textContent: "📎 " + f.name }));
      }
    });
    el.insertBefore(box, el.querySelector(".bubble"));
    if (!text) el.querySelector(".bubble").remove();
  }
  chat.appendChild(el);
  el.scrollIntoView({ behavior: animate ? "smooth" : "auto", block: "end" });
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

// ---------- Jonli javob (SSE oqimi) ----------
async function* readEvents(res) {
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const line = buf.slice(0, i).trim();
      buf = buf.slice(i + 2);
      if (line.startsWith("data:")) {
        try { yield JSON.parse(line.slice(5)); } catch { /* buzilgan bo'lak */ }
      }
    }
  }
}

async function send(text) {
  text = text.trim();
  if ((!text && !pendingFiles.length) || busy) return;
  const files = pendingFiles.splice(0);
  renderPendingFiles();
  busy = true; sendBtn.disabled = true;
  stopAudio();
  addMessage("user", text, [], [], "", true, files);
  input.value = "";
  setState("thinking");
  let typing = addTyping();
  let botEl = null, answer = "", finished = false;
  const showError = (msg) => {
    if (typing) { typing.remove(); typing = null; }
    addMessage("bot error", "⚠ " + msg);
  };
  try {
    const res = await fetch("/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId, message: text,
        attachments: files.map((f) => ({ name: f.name, mime: f.mime, data_b64: f.b64 })),
      }),
    });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      showError(typeof data.detail === "string" ? data.detail : `Server xatosi (${res.status})`);
    } else {
      for await (const ev of readEvents(res)) {
        if (ev.type === "delta") {
          if (typing) { typing.remove(); typing = null; }
          if (!botEl) botEl = addMessage("bot", "");
          answer += ev.text;
          botEl.querySelector(".bubble").innerHTML = renderMarkdown(answer);
          botEl.scrollIntoView({ block: "end" });
        } else if (ev.type === "done") {
          finished = true;
          if (typing) { typing.remove(); typing = null; }
          if (!botEl) botEl = addMessage("bot", answer);
          renderExtras(botEl, ev.actions || [], ev.links || [], ev.provider || "", ev.images || []);
          if (answer) addCopyButton(botEl, () => answer);
        } else if (ev.type === "error") {
          showError(ev.message || "Xato");
        }
      }
      if (!finished && !botEl && typing) showError("Javob kelmadi. Qayta urinib ko'ring.");
    }
  } catch (e) {
    showError("Serverga ulanib bo'lmadi. Internet yoki server ishlayotganini tekshiring.");
  } finally {
    if (typing) typing.remove();
    busy = false; sendBtn.disabled = false;
    input.focus();
  }
  // Ovozli suhbatda javob har doim o'qiladi, keyin mikrofon yana yoqiladi
  if (finished && (voiceOn || convo) && answer) await speak(answer); else setState("idle");
  if (convo) setTimeout(startListening, 300);
}

form.addEventListener("submit", (e) => { e.preventDefault(); send(input.value); autoGrow(); });
function autoGrow() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 180) + "px";
}
input.addEventListener("input", autoGrow);
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
});
document.querySelectorAll(".sugg").forEach((b) => b.addEventListener("click", () => send(b.textContent)));

// ---------- Oldingi suhbatni yuklash (doimiy xotiradan) ----------
async function loadHistory() {
  try {
    const res = await fetch(`/api/history?session_id=${encodeURIComponent(sessionId)}`);
    if (!res.ok) return;
    const { messages } = await res.json();
    (messages || []).forEach((m) => {
      addMessage("user", m.user_text, [], [], "", false);
      addMessage("bot", m.answer, [], [], m.provider || "", false);
    });
  } catch { /* tarix bo'lmasa ham ishlayveradi */ }
}

// ---------- Ovoz chiqarish (server: edge-tts, o'zbekcha) ----------
function cleanForSpeech(s) {
  return s.replace(/```[\s\S]*?```/g, " ").replace(/https?:\/\/\S+/g, "")
    .replace(/^\s*([-*•]|\d+[.)])\s+/gm, "").replace(/[*_#`>\[\]]/g, "").trim();
}
// Uzun javobda faqat qisqa mazmuni o'qiladi (to'liq matn ekranda turadi)
function speechSummary(s) {
  const firstBlock = s.split(/\n\s*\n|\n\s*#/)[0];
  let text = cleanForSpeech(firstBlock || s);
  if (text.length <= 450) return text;
  const cut = text.slice(0, 450);
  const end = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("! "), cut.lastIndexOf("? "));
  return end > 150 ? cut.slice(0, end + 1) : cut + "…";
}
function stopAudio() {
  if (audio) { audio.pause(); audio = null; }
}
async function speak(text) {
  const clean = speechSummary(text).slice(0, 1400);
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
// Mikrofon bosilganda "ovozli suhbat" boshlanadi: siz gapirasiz → Jarvis javob beradi va
// o'qib beradi → mikrofon o'zi yana yoqiladi. Mikrofonni yana bosguncha (yoki "to'xta"
// deguningizcha, yoki Esc) davom etadi.
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
const STOP_WORDS = /^(to'?xta|to‘xta|bas|yetarli|tamom|stop|xayr)\b/i;
const MAX_SILENT = 2; // shuncha marta jim tursangiz suhbat o'zi tugaydi
let recog = null, listening = false, convo = false, heard = false, silentTurns = 0;

function startListening() {
  if (!recog || !convo || listening || busy) return;
  stopAudio();
  heard = false;
  listening = true; micBtn.classList.add("on");
  setState("listening");
  try { recog.start(); } catch { /* allaqachon ishlayapti */ }
}
function stopConvo(note) {
  convo = false; silentTurns = 0;
  micBtn.classList.remove("convo");
  micBtn.title = "Ovozli suhbat (Ctrl+Space)";
  if (listening) recog.stop();
  if (!busy && !audio) setState("idle");
  if (note) statusEl.textContent = note;
}

if (!SR) {
  micBtn.title = "Bu brauzer ovozni tanimaydi. Chrome yoki Edge'dan foydalaning.";
  micBtn.disabled = true;
} else {
  recog = new SR();
  recog.lang = "uz-UZ";
  recog.interimResults = true;
  recog.continuous = false;
  micBtn.title = "Ovozli suhbat (Ctrl+Space)";

  recog.onresult = (e) => {
    let text = "";
    for (const r of e.results) text += r[0].transcript;
    input.value = text;
    if (e.results[e.results.length - 1].isFinal) {
      heard = true; silentTurns = 0;
      recog.stop();
      if (convo && STOP_WORDS.test(text.trim())) {
        input.value = "";
        stopConvo("Ovozli suhbat tugadi");
        return;
      }
      send(text);
    }
  };
  recog.onend = () => {
    listening = false; micBtn.classList.remove("on");
    if (convo && !heard && !busy) {
      // Hech narsa eshitilmadi — yana tinglaymiz, ko'p jim tursa suhbatni yopamiz
      if (++silentTurns >= MAX_SILENT) { stopConvo("Jim turdingiz — ovozli suhbat to'xtadi"); return; }
      setTimeout(startListening, 200);
      return;
    }
    if (!busy && !audio) setState("idle");
  };
  recog.onerror = (e) => {
    if (e.error === "not-allowed" || e.error === "service-not-allowed") {
      stopConvo();
      addMessage("bot error", "⚠ Mikrofonga ruxsat berilmadi. Brauzer sozlamalarida ruxsat bering.");
    }
  };

  micBtn.addEventListener("click", () => {
    if (convo && audio) { stopAudio(); return; } // Jarvisning gapini bo'lib, darhol tinglash
    if (convo) { stopConvo("Ovozli suhbat tugadi"); return; }
    convo = true; silentTurns = 0;
    micBtn.classList.add("convo");
    micBtn.title = "Ovozli suhbatni to'xtatish";
    startListening();
  });
}

// Ctrl + Bo'sh joy = ovozli suhbat; Esc = to'xtatish
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.code === "Space") { e.preventDefault(); micBtn.click(); }
  if (e.key === "Escape" && convo) { stopAudio(); stopConvo("Ovozli suhbat tugadi"); }
});

// Internetdagi saytda kompyuterni boshqaradigan tayyor savollarni yashiramiz
fetch("/api/config").then((r) => r.json()).then((cfg) => {
  if (cfg.labels) ACTION_NAMES = cfg.labels;
  if (cfg.public) document.querySelectorAll(".sugg[data-local]").forEach((b) => b.remove());
}).catch(() => {});
loadHistory();

input.focus();


// ---------- Fayllar: 📎 tugmasi, rasmni joylash (Ctrl+V), sudrab tashlash ----------
const pendingFiles = [];
const fileInput = $("file-input"), filesBox = $("files");
const MAX_FILES = 3, MAX_MB = 8;
const ALLOWED = ["image/png", "image/jpeg", "image/webp", "image/gif", "application/pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "text/plain", "text/markdown", "text/csv", "application/json"];

function guessMime(file) {
  if (file.type) return file.type;
  const ext = file.name.split(".").pop().toLowerCase();
  return { md: "text/markdown", txt: "text/plain", csv: "text/csv", json: "application/json",
    docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document", pdf: "application/pdf" }[ext] || "";
}

function readAsBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(",", 2)[1] || "");
    r.onerror = () => reject(r.error);
    r.readAsDataURL(file);
  });
}

async function addFiles(list) {
  for (const file of list) {
    const mime = guessMime(file);
    if (pendingFiles.length >= MAX_FILES) { alert(`Bir xabarga ko'pi bilan ${MAX_FILES} ta fayl.`); break; }
    if (!ALLOWED.includes(mime)) { alert(`"${file.name}" turi qo'llab-quvvatlanmaydi. Rasm, PDF, Word (.docx) yoki matn fayl yuklang.`); continue; }
    if (file.size > MAX_MB * 1024 * 1024) { alert(`"${file.name}" juda katta (ko'pi bilan ${MAX_MB} MB).`); continue; }
    const b64 = await readAsBase64(file);
    const preview = mime.startsWith("image/") ? `data:${mime};base64,${b64}` : "";
    pendingFiles.push({ name: file.name || "rasm.png", mime, b64, preview });
  }
  renderPendingFiles();
  input.focus();
}

function renderPendingFiles() {
  filesBox.innerHTML = "";
  filesBox.hidden = pendingFiles.length === 0;
  pendingFiles.forEach((f, i) => {
    const chip = document.createElement("span");
    chip.className = "file-chip";
    if (f.preview) chip.appendChild(Object.assign(document.createElement("img"), { src: f.preview, alt: "" }));
    chip.appendChild(document.createTextNode((f.preview ? "" : "📎 ") + f.name));
    const x = Object.assign(document.createElement("button"), { type: "button", className: "chip-x", textContent: "×", title: "Olib tashlash" });
    x.onclick = () => { pendingFiles.splice(i, 1); renderPendingFiles(); };
    chip.appendChild(x);
    filesBox.appendChild(chip);
  });
}

$("attach").addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => { addFiles([...fileInput.files]); fileInput.value = ""; });
input.addEventListener("paste", (e) => {
  const files = [...(e.clipboardData?.files || [])];
  if (files.length) { e.preventDefault(); addFiles(files); }
});
document.addEventListener("dragover", (e) => { e.preventDefault(); document.body.classList.add("dragging"); });
document.addEventListener("dragleave", (e) => { if (!e.relatedTarget) document.body.classList.remove("dragging"); });
document.addEventListener("drop", (e) => {
  e.preventDefault(); document.body.classList.remove("dragging");
  if (e.dataTransfer?.files?.length) addFiles([...e.dataTransfer.files]);
});
