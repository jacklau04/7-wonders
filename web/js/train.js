// Train an AI: how to teach a network with the kit in training/, on your own computer.
const kitAddress = "https://github.com/itsjacklau/7-wonders";
const kitGuide = kitAddress + "/tree/main/training#readme";
const learning = [
  ["It plays itself", "Thousands of games at once, with every seat played by the same network."],
  ["It sees who won", "First place is worth the most, and last place the least."],
  ["It adjusts", "Moves that went better than expected become more likely. Then it plays again."],
];
const trainingSteps = [
  ["Get the game", "You need a Mac or Linux, with Git, Python 3.11 or later and a C compiler. On a Mac, <code>xcode-select --install</code> gives you Git and the compiler.", `git clone ${kitAddress}\ncd 7-wonders/training`],
  ["Train", "Start with ten minutes. Run the last line again to go on learning.", "make\n./train my.net --minutes 10"],
  ["Test it", "Your network plays 100 games against Hard bots.", "python3 match.py my.net 100"],
  ["Play against it", "Open the address it shows, and choose <b>Expert</b> bots. They now use your network.", "cp my.net ../seven_wonders/expert.bin\ncd ..\npython3 -m seven_wonders"],
];
const trainingResults = [
  ["1 minute", "85,000", "62%"],
  ["10 minutes", "685,000", "89%"],
  ["40 minutes, the Expert bot here", "2.97 million", "93%"],
];
const agentTask = `Clone ${kitAddress} and read training/README.md. Train a network for 10 minutes, test it against Hard bots, and tell me how strong it is. Then suggest one change to the training that could make it stronger, and try it.`;
const goFurther = [
  ["Change how it learns", "<code>learn.py</code> is a small PyTorch trainer. It can copy the Expert first, which is faster than starting from nothing."],
  ["Use your own method", "The game comes as Gymnasium and PettingZoo environments, for any learning library."],
  ["Let an AI agent do it", "Give this task to Claude Code, Codex or another coding agent.", agentTask],
];
function trainPage() {
  let blocks = 0;
  const copyable = (text, label) => {
    const id = "train-" + ++blocks;
    return `<div class="copyable"><pre id="${id}">${esc(text)}</pre><button type="button" title="${label}" data-cmd="copyText:${id}">Copy</button></div>`;
  };
  return `<section class="train">
 <h2>How it learns</h2>
 <ol class="train-tiles">${map(learning, ([title, text], i) => `<li><b class="step-number">${i + 1}</b><h3>${title}</h3><p>${text}</p></li>`)}</ol>
 <h2>Start here</h2>
 <ol class="train-steps">${map(trainingSteps, ([title, text, code], i) => `<li><b class="step-number">${i + 1}</b><div><h3>${title}</h3><p>${text}</p></div>${copyable(code, "Copy the commands of step " + (i + 1))}</li>`)}</ol>
 <h2>What to expect</h2>
 <div class="scroll"><table class="ranks results"><thead><tr><th>Training</th><th>Games it played</th><th>Wins against Hard bots</th></tr></thead><tbody>${map(trainingResults, (r) => `<tr>${map(r, (cell) => `<td>${cell}</td>`)}</tr>`)}</tbody></table></div>
 <p class="ranks-note">With every expansion, at tables of 3 to 7. An equal player would win 22%. Times are for an Apple M5.</p>
 <h2>Go further</h2>
 <ul class="train-tiles further">${map(goFurther, ([title, text, task]) => `<li><h3>${title}</h3><p>${text}</p>${task ? copyable(task, "Copy the task") : ""}</li>`)}</ul>
 </section>`;
}
