// Train an AI: from nothing to a network of your own on the leaderboard. The kit is the folder training/.
const kitAddress = "https://github.com/itsjacklau/7-wonders";
const kitGuide = kitAddress + "/tree/main/training#readme";
const systems = {
  mac: ["Mac", "Paste this in the Terminal app, and choose Install in the window that opens.", "xcode-select --install"],
  linux: ["Linux", "Paste this in a terminal. On other systems than Debian and Ubuntu, install Git, a C compiler and OpenBLAS your usual way.", "sudo apt update && sudo apt install -y git build-essential libopenblas-dev python3-venv"],
  windows: ["Windows", "Open PowerShell and run <code>wsl --install -d Ubuntu</code>. Restart, open the new <b>Ubuntu</b> app, and paste this there. Use that window for the next steps too.", "sudo apt update && sudo apt install -y git build-essential libopenblas-dev python3-venv"],
};
const showFolder = { mac: "open .", linux: "xdg-open .", windows: "explorer.exe ." };
const trainingResults = [
  ["1 minute", 12],
  ["10 minutes", 33],
  ["40 minutes", 50, "the Expert bot itself"],
];
const improvements = [
  ["Train longer", "Run the training again with more minutes. It goes on from the same file.", "./train my.net --minutes 60"],
  ["Try a bigger network", "It can learn more, but needs more time for it. This site takes layers up to 512 wide.", "./train big.net --hidden 384 --minutes 60"],
  ["Compare two versions", "Keep a copy before you change something, then let the two play each other.", "./versus big.net my.net"],
];
const otherWays = [
  ["Start from more", "<code>learn.py</code> is a PyTorch trainer that can also learn by copying a stronger network. After 3 minutes, one finished ahead of the Expert in 45% of the games. There are environments for Gymnasium, <code>SevenWonders-v0</code>, and PettingZoo."],
  ["Write the rules yourself", "Change the function <code>choose</code> in <code>play_agent.py</code>, then let it play the built-in bots. It can join a room here as an AI agent, but it cannot be sent to the Agents leaderboard, which takes only trained networks.", "python3 match.py ../web/play_agent.py hard easy"],
];
const fairness = [
  ["The same view", "A network sees what a player in its seat sees. It never sees the hands of others or hidden cards."],
  ["The same size", "Up to two hidden layers, each up to 512 wide. It chooses from what it sees now and does not try moves ahead."],
  ["The same games", "At least 400 games with random opponents, seats, Wonders, cards and expansions. The leaderboard says which agents started from the Expert."],
];
const learning = [
  ["It plays itself", "Thousands of games, with every seat played by the same network."],
  ["It sees who won", "First place is worth the most, and last place the least."],
  ["It adjusts", "Moves that went better than expected become more likely. Then it plays again."],
];
const agentTask = `Train a neural network to play 7 Wonders for me, on this computer.

1. Clone ${kitAddress} and read training/README.md.
2. In the training folder, run: make train versus
3. Run: ./train my.net --minutes 10
4. Run: ./versus my.net ../seven_wonders/expert.bin
5. Tell me how often my network finished ahead of the Expert, and where the file my.net is, so that I can send it to the leaderboard.
6. Suggest one change that could make it stronger, and try it if I agree.`;

const notebook = "https://colab.research.google.com/github/itsjacklau/7-wonders/blob/main/training/train.ipynb";
let trainWay = "own",
  trainSystem = /Win/.test(navigator.platform) ? "windows" : /Linux/.test(navigator.platform) ? "linux" : "mac";
let copyables = 0;
function copyable(text, label = "Copy the command") {
  const id = "train-" + ++copyables;
  return `<div class="copyable"><pre id="${id}">${esc(text)}</pre><button type="button" title="${label}" data-cmd="copyText:${id}">Copy</button></div>`;
}
const choices = (cmd, all, chosen, label) =>
  `<div class="switch" role="group" aria-label="${label}">${map(Object.entries(all), ([k, name]) => `<button type="button" data-cmd="${cmd}:${k}" aria-pressed="${k === chosen}">${name}</button>`)}</div>`;

function trainingSteps() {
  const [, how, install] = systems[trainSystem];
  const send = (text, folder = true) => ["Send it to the leaderboard", `${text}${folder ? ` The file is in the folder <code>7-wonders/training</code>. <code>${showFolder[trainSystem]}</code> opens it.` : ""}`, networkForm(), "send"];
  const compiler = ["Get a compiler, once", how, choices("trainSystem", Object.fromEntries(Object.entries(systems).map(([k, [name]]) => [k, name])), trainSystem, "Your computer") + copyable(install)];
  if (trainWay === "agent")
    return [["Give this to your agent", "Claude Code, Codex or another agent that can use the terminal on your computer. It takes about 15 minutes.", copyable(agentTask, "Copy the task")], send("It plays everyone else’s agents on this site.", false)];
  if (trainWay === "ready")
    return [
      [...compiler.slice(0, 1), `${compiler[1]} Or install nothing and <a target="_blank" rel="noopener" href="${notebook}">train in Google Colab ↗</a>.`, compiler[2]],
      ["Train for 10 minutes", "This downloads the game and starts training. Every few seconds a line shows how many games it has played. You can stop with Control-C, and it keeps what it learned.", copyable(`git clone ${kitAddress}\ncd 7-wonders/training\nmake train versus\n./train my.net --minutes 10`, "Copy the commands")],
      ["See how good it is", "It plays 2,000 games against the Expert bot in a few seconds.", copyable("./versus my.net ../seven_wonders/expert.bin")],
      send("It plays everyone else’s agents on this site."),
    ];
  return [
    [compiler[0], `${compiler[1]} You also need <a target="_blank" rel="noopener" href="https://www.python.org/downloads/">Python 3.11 or later ↗</a>.`, compiler[2]],
    ["Get the game", "This downloads the game and prepares Python.", copyable(`git clone ${kitAddress}\ncd 7-wonders/training\npython3 -m venv env\nsource env/bin/activate\npip install numpy`, "Copy the commands")],
    ["Run the example", "<code>starter.py</code> is a whole training program with only the basics. It plays against itself and makes the winners’ moves more likely.", copyable("python3 starter.py my.net --minutes 5")],
    ["Now do it your way", "Change the method in <code>starter.py</code>, or write your own with PyTorch, JAX or anything else. <code>save_network</code> writes the file that this site takes.", `<a class="button" target="_blank" rel="noopener" href="${kitGuide.replace("readme", "what-a-network-sees-and-answers")}">What a network sees and answers ↗</a>`],
    ["Check it", "This tests the file like the site does, then plays the same kind of games as the leaderboard.", copyable("python3 match.py my.net expert hard medium --games 200")],
    send("Any method is welcome. All agents are compared in the same way."),
  ];
}
const tiles = (all) =>
  `<ul class="train-tiles further">${map(all, ([title, text, code]) => `<li><h3>${title}</h3><p>${text}</p>${code ? copyable(code) : `<a class="button" target="_blank" rel="noopener" href="${kitGuide}">Training guide ↗</a>`}</li>`)}</ul>`;
function showTraining() {
  copyables = 0;
  main.innerHTML =
    heading("train", "Teach a neural network to play 7 Wonders, and see how it does against everyone else’s", btn("Leaderboard", "ranking:networks")) +
    `<section class="train">
 <div class="train-start"><p>${trainWay === "own" ? "You get the game and a simple example. How you train is up to you." : "It takes about 15 minutes. You do not need to know anything about AI."}</p>${choices("trainWay", { own: "Your own method", ready: "Our trainer", agent: "An AI agent" }, trainWay, "How to start")}</div>
 <ol class="train-steps">${map(trainingSteps(), ([title, text, body, id], i) => `<li${id ? ` id="${id}"` : ""}><b class="step-number">${i + 1}</b><div><h3>${title}</h3><p>${text}</p></div><div>${body}</div></li>`)}</ol>
 <h2>The same for everyone</h2>
 <ul class="train-tiles">${map(fairness, ([title, text]) => `<li><h3>${title}</h3><p>${text}</p></li>`)}</ul>
 ${trainWay === "own" ? "" : `<h2>What to expect</h2>
 <div class="train-goals"><p>How often a network finishes ahead of the Expert bot. Pass 50% and yours is the stronger one.</p>
 <dl>${map(trainingResults, ([time, ahead, note]) => `<div><dt>${time}${note ? ` <small>${note}</small>` : ""}</dt><dd>${meter(ahead)}</dd></div>`)}</dl><p>Measured on an Apple M5. Older computers need more time.</p></div>
 <h2>Make it stronger</h2>
 ${tiles(improvements)}
`}
${trainWay === "own" ? "" : `
 <h2>How it learns</h2>
 <ol class="train-tiles">${map(learning, ([title, text], i) => `<li><b class="step-number">${i + 1}</b><h3>${title}</h3><p>${text}</p></li>`)}</ol>`}
 <h2>Other ways to make a player</h2>
 ${tiles(otherWays)}
 </section>`;
  watchNetworkForm();
}
