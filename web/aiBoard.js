
const ROWS = 6;
const COLS = 7;
const STEP_PX = 90;

let pieceType = "Normal";
let firstColumn = null;
let waiting = false;
let state = null;
let moveList = []
let human = 1

window.onload = function () {
  buildBoard();
  newGame(true);
};

function buildBoard() {
  const board = document.getElementById("board");
  for (let r = 0; r < ROWS; r++) {
    for (let c = 0; c < COLS; c++) {
      const tile = document.createElement("div");
      tile.id = r + "-" + c;
      tile.classList.add("tile");
      tile.addEventListener("click", onTileClick);
      board.append(tile);
    }
  }

  const buttons = document.getElementById("buttons");
  for (let c = 0; c < COLS; c++) {
    const placer = document.createElement("div");
    placer.id = c + " Button";
    placer.classList.add("placer");
    placer.addEventListener("click", onColumnClick);
    buttons.append(placer);
  }

  const swapper = document.createElement("div");
  swapper.id = "swapper";
  swapper.classList.add("swapper");
  swapper.innerText = pieceType;
  swapper.addEventListener("click", onSwapClick);
  document.getElementById("piece-choice").append(swapper);

  const controls = document.createElement("div");
  controls.id = "new-game";
  for (const [label, humanFirst] of [["New game: you first", true], ["New game: AI first", false]]) {
    const button = document.createElement("button");
    button.classList.add("new-game-btn");
    button.innerText = label;
    button.addEventListener("click", () => onNewGameClick(humanFirst));
    controls.append(button);
  }
  document.getElementById("outside-area").append(controls);
  
}

async function postJSON(url, data) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const body = await res.json();
  if (!res.ok) {
    console.log("Server error:", body.error);
    return null;
  }
  return body;
}

async function newGame(humanFirst) {
  human = humanFirst ? 1 : -1;
  moveList = [];
  setWaiting(true);
  const res = await postJSON("/new", { human_first: humanFirst});
  if (res) {
    render(res.state);
    if (!humanFirst) {
      
      for (var i = 0; i < 7; i++) {
        document.getElementById(i + " Button").style.backgroundColor = "green";
      }
      await aiTurn();
    }
    else {
      
      for (var i = 0; i < 7; i++) {
        document.getElementById(i + " Button").style.backgroundColor = "red";
      }
    }
  }
  setWaiting(false);
  showResult();
}

async function sendMove(moveData) {
  if (waiting) return;
  setWaiting(true);
  const step = await postJSON("/move", {moves: moveList, human: human, move: moveData});
  if (step) {
    await playStep(step);
    if (!state.gameOver) await aiTurn();
  }
  setWaiting(false);
  showResult();
}

async function aiTurn() {
  setStatus("Thinking...");
  const step = await postJSON("/ai", {moves: moveList, human: human});
  setStatus("");
  if (step) await playStep(step);
}

function setWaiting(on) {
  waiting = on;
}

function setStatus(text) {
  document.getElementById("winner").innerText = text;
  document.getElementById("winner").style.color = "black";
}

function showResult() {
  if (!state || !state.gameOver) {
    setStatus("");
    return;
  }
  const winner = document.getElementById("winner");
  if (state.winner == 2) {
    winner.innerText = "DRAW";
    winner.style.color = "brown";
  }
  else if (state.winner == -1) {
    winner.innerText = "GREEN WINS";
    winner.style.color = "green";
  }
  else {
    winner.innerText = "RED WINS";
    winner.style.color = "red";
  }
}

function onColumnClick() {
  if (waiting || !state || state.gameOver) return;
  const col = parseInt(this.id.split(" ")[0]);

  if (pieceType === "Normal") {
    sendMove({ observe: false, Col: [col]});
    return;
  }

  if (firstColumn === null) {
    firstColumn = col;
    document.getElementById(col + " Button").classList.add("mark");
  } else {
    const first = firstColumn;
    firstColumn = null;
    for (var i = 0; i < COLS; i++) {
      document.getElementById(i + " Button").classList.remove("mark");
    }

    sendMove({ observe: false, Col: [first, col] });
  }
}

function onTileClick() {
  if (waiting || !state || state.gameOver) return;
  if (firstColumn !== null) return;   // finish the quantum move first
  const [r, c] = this.id.split("-").map(Number);

  if (state.ghost_board[r][c] !== -1) {
    sendMove({ observe: true, Row: r, Col: [c] });
  }
}

function onNewGameClick(humanFirst) {
  if (waiting) return;   // don't start a new game while the AI is thinking
  firstColumn = null;
  for (let i = 0; i < COLS; i++) {
    document.getElementById(i + " Button").classList.remove("mark");
  }

  newGame(humanFirst);
}

function onSwapClick() {
  if (waiting || firstColumn !== null) return;
  pieceType = pieceType === "Normal" ? "Quantum" : "Normal";
  updateSwapper();
}

// Color the Normal/Quantum toggle for whoever is to move
function updateSwapper() {
  const swapper = document.getElementById("swapper");
  swapper.innerText = pieceType;
  if (!state) return;
  if (state.curr_player == 1) {
    swapper.style.backgroundColor = pieceType === "Normal" ? "Red" : "Pink";
  }
  else {
    swapper.style.backgroundColor = pieceType === "Normal" ? "Green" : "rgb(144, 238, 144)";
  }
}

function render(newState) {
  state = newState;
  updateSwapper();
  for (let r = 0; r < ROWS; r++) {
    for (let c = 0; c < COLS; c++) {
      const tile = document.getElementById(r + "-" + c);
      tile.classList.remove("red-piece", "green-piece",
                            "quantum-red-piece", "quantum-green-piece");
      tile.innerText = "";

      const owner = state.owner_board[r][c];
      const ghost = state.ghost_board[r][c];

      if (owner == 1) {
        if (ghost == -1) {
          tile.classList.add("red-piece");
        }
        else {
          tile.classList.add("quantum-red-piece");
          tile.innerText = ghost;
        }
      }
      else if (owner == -1) {
        if (ghost == -1) {
          tile.classList.add("green-piece");
        }
        else {
          tile.classList.add("quantum-green-piece");
          tile.innerText = ghost;
        }
      }
    }
  }
}

async function playStep(step) {
  moveList.push(step.action);
  if (step.kind === "drop") {
    render(step.state);
    await Promise.all(step.cells.map(([r, c]) => animateFall(r, c, -1)));
    return;
  }

  const [pr, pc] = step.partner;
  const [kr, kc] = step.kept;
  await animatePop(pr, pc);

  render(step.state);
  const animations = [];
  for (let r = 1; r <= pr; r++) {
    if (state.owner_board[r][pc] !== 0) animations.push(animateFall(r, pc, r - 1));
  }
  const keptRow = (kc === pc && kr < pr) ? kr + 1 : kr;
  animations.push(animateSolidify(keptRow, kc));
  await Promise.all(animations);
}

function makeFloater(tile) {
  const floater = tile.cloneNode(true);
  floater.removeAttribute("id");
  floater.classList.add("anim-piece");
  floater.style.left = tile.offsetLeft + "px";
  floater.style.top = tile.offsetTop + "px";
  document.getElementById("board").append(floater);
  tile.classList.add("hidden-piece");
  return floater;
}

async function animateFall(r, c, fromRow) {
  const tile = document.getElementById(r + "-" + c);
  const rows = r - fromRow;
  const distance = rows * STEP_PX;
  const floater = makeFloater(tile);
  //const bounce = Math.min(12, 4 + rows * 2);

  const anim = floater.animate([
    { transform: `translateY(${-distance}px)`, easing: "cubic-bezier(0.55, 0, 1, 0.45)" },
    //{ transform: "translateY(0)", offset: 0.8, easing: "ease-out" },
    //{ transform: `translateY(${-bounce}px)`, offset: 0.9, easing: "ease-in" },
    { transform: "translateY(0)" },
  ], { duration: 140 + 110 * Math.sqrt(rows) });

  await anim.finished;
  floater.remove();
  tile.classList.remove("hidden-piece");
}

// A quantum piece disappears with a small pop and a ring burst.
async function animatePop(r, c) {
  const tile = document.getElementById(r + "-" + c);
  const color = getComputedStyle(tile).backgroundColor;
  const floater = makeFloater(tile);

  const ring = document.createElement("div");
  ring.classList.add("pop-ring");
  ring.style.left = tile.offsetLeft + "px";
  ring.style.top = tile.offsetTop + "px";
  ring.style.borderColor = color;
  document.getElementById("board").append(ring);

  const popAnim = floater.animate([
    { transform: "scale(1)", opacity: 1 },
    { transform: "scale(1.25)", opacity: 1, offset: 0.35 },
    { transform: "scale(0.1)", opacity: 0 },
  ], { duration: 280, easing: "ease-in" });

  const ringAnim = ring.animate([
    { transform: "scale(0.7)", opacity: 0.9 },
    { transform: "scale(1.6)", opacity: 0 },
  ], { duration: 380, easing: "ease-out" });

  await Promise.all([popAnim.finished, ringAnim.finished]);
  floater.remove();
  ring.remove();
  tile.classList.remove("hidden-piece");
}

// The observed ghost becoming real gets a small pulse.
async function animateSolidify(r, c) {
  const tile = document.getElementById(r + "-" + c);
  const anim = tile.animate([
    { transform: "scale(1)" },
    { transform: "scale(1.15)" },
    { transform: "scale(1)" },
  ], { duration: 260, easing: "ease-out" });
  await anim.finished;
}
