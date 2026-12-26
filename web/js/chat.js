// Chat with everyone, or only with your partner.
const chat = $("#chat");
const lastRead = {};
let unreadTeam = false;
const newest = (list) => JSON.stringify(list.at(-1) ?? null);
// Partners also share a private chat, once the teams are fixed.
const teamCode = (s) => (s?.teams && s.phase !== "lobby" && !s.players[mateOf(s, s.me)].bot ? s.code + ":team" : null);
const atTable = () => ["playing", "setup"].includes(state?.phase) && !state.watching;
const askChat = (channel, message, latest = false) =>
  post({
    op: "chat",
    code: channel.split(":")[0],
    team: channel.endsWith(":team"),
    message,
    latest,
    playing: atTable(),
  });
// Mark the chat button when a room message arrives while the chat is closed.
async function checkUnread() {
  const code = state.code,
    channels = [code, teamCode(state)].filter(Boolean);
  try {
    const answers = await Promise.all(channels.map((c) => askChat(c, undefined, true)));
    if (answers.some((s) => !s.messages) || code !== state?.code || !chat.hidden) return;
    const unread = channels.filter((c, i) => (lastRead[c] ??= newest(answers[i].messages)) !== newest(answers[i].messages));
    unreadTeam = unread.includes(teamCode(state));
    root.toggleAttribute("data-unread", unread.length > 0);
  } catch {
    // The room sync already reports a lost connection.
  }
}
async function messages(message) {
  const channel = chatCode;
  try {
    const s = await askChat(channel, message);
    if (channel !== chatCode || chat.hidden) return;
    if (s.signedOut) return signUp();
    if (!s.messages) return;
    lastRead[channel] = newest(s.messages);
    root.removeAttribute("data-unread");
    const list = $("#messages"),
      html =
        map(
          s.messages,
          (m) => `<div><b>${esc(m.name)}</b> ${esc(m.body)}</div>`,
        ) || `<p>${channel || s.everything ? "No messages yet." : "You see what people write while you are online."}</p>`;
    if (html !== stamp) {
      stamp = html;
      list.innerHTML = html;
      list.scrollTop = list.scrollHeight;
    }
  } catch {
    if (message) notify("Message not sent. Try again.");
  }
}
$("#talk").onclick = () => {
  if (!chat.hidden) {
    chat.hidden = true;
    return;
  }
  $("#game-log").hidden = true;
  openChat((unreadTeam && teamCode(state)) || state?.code || "");
};
function openChat(channel) {
  chatCode = channel;
  unreadTeam = false;
  stamp = "";
  chat.hidden = false;
  const team = teamCode(state);
  const tab = (name, code) => `<button type="button" data-cmd="chatWith:${code === team ? "team" : ""}" aria-pressed="${code === channel}" class="${code === channel ? "primary" : ""}">${name}</button>`;
  chat.innerHTML = `<div class="bar"><h3>${state ? "Room " + state.code : "Lobby"} chat</h3>${btn("×", "closeChat")}</div>${team ? `<div class="chat-with">${tab("Everyone", state.code)}${tab("Partner only", team)}</div>` : ""}<div id="messages"></div><form><input aria-label="Message" required maxlength="300" autocomplete="off" placeholder="${channel === team ? "Write to your partner" : "Write a message"}"><button>Send</button></form>`;
  chat.querySelector("form").onsubmit = (e) => {
    e.preventDefault();
    const input = chat.querySelector("input");
    messages(input.value);
    input.value = "";
  };
  messages();
  // On a touch screen the keyboard would cover the messages.
  if (matchMedia("(hover: hover)").matches) chat.querySelector("input").focus();
}
