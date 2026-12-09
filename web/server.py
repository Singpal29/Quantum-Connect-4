import argparse
import uuid
import threading

import torch
import config
import qc4.players as players
import qc4.model as model
import qc4.engine as engine
from flask import Flask, request, jsonify
import time

net = model.Model(config.ROWS, config.COLS)
net.load_state_dict(torch.load("models/gen_200.pt", map_location = "cpu"))
#net = players.load_generation(1, 200)
games = {}
games_lock = threading.Lock()
temperature = .5
first_moves = 6
MAX_IDLE = 60 * 60


def snapshot(game):
  return {
      "owner_board": game.owner_board,
      "ghost_board": game.ghost_board,
      "curr_player": game.curr_player,
      "gameOver": game.gameOver,
      "winner": game.winner,
      "legal_moves": game.legal_moves(),
  }

def prune_sessions():
  now = time.time()
  with games_lock:
    stale = [gid for gid, s in games.items() if now - s["last_used"] > MAX_IDLE]
    for gid in stale:
      del games[gid]

def apply_step(action, session):
  game = session["game"]
  observe = config.COLS <= action < config.COLS + config.ROWS * config.COLS
  old_owner = [row[:] for row in game.owner_board]

  if observe:
    r = action // config.COLS - 1
    c = action % config.COLS
    gid = game.ghost_board[r][c]
    partner = next([pr, pc]
                    for pr in range(config.ROWS)
                    for pc in range(config.COLS)
                    if game.ghost_board[pr][pc] == gid and (pr, pc) != (r, c))
    step = {"kind": "observe", "kept": [r, c], "partner": partner}
    game.apply(action)
  else:
    game.apply(action)
    cells = [[r, c]
             for r in range(config.ROWS)
             for c in range(config.COLS)
             if old_owner[r][c] == 0 and game.owner_board[r][c] != 0]
    step = {"kind": "drop", "cells": cells}

  step["state"] = snapshot(game)
  return step


app = Flask(__name__, static_folder=".", static_url_path="")
def get_session():
  game_id = request.get_json().get("game_id")
  with games_lock:
    session = games.get(game_id)
    if session is not None:
      session["last_used"] = time.time()
    return games.get(game_id)
  

@app.route("/")
def index():
  return app.send_static_file("layout.html")

@app.route("/new", methods=["POST"])
def new():
  data = request.get_json()
  game_id = str(uuid.uuid4())
  session = {
    "game": engine.Game(),
    "human": 1 if data["human_first"] else -1,
    "player": players.NetworkPlayer(net, 500, temperature, first_moves),
    "lock": threading.Lock(),
    "last_used": time.time()
  }
  prune_sessions()
  with games_lock:
    games[game_id] = session
  return jsonify({"game_id": game_id, "state": snapshot(session["game"])})

@app.route("/move", methods=["POST"])
def move():
  session = get_session()
  if session is None: return jsonify({"error": "unknown game"}), 404
  data = request.get_json()
  with session["lock"]:
    game = session["game"]
    if game.gameOver or game.curr_player != session["human"]:
      return jsonify({"error": "not your turn"}), 409
    
    if data["observe"]:
      action = (data["Row"] + 1) * config.COLS + data["Col"][0]
    else:
      if len(data["Col"]) == 1:
        action = data["Col"][0]
      else:
        a, b = sorted(data["Col"])
        action = config.COLS + config.ROWS * config.COLS + a * config.COLS - a * (a - 1) // 2 + (b - a)
    if action not in game.legal_moves():
      return jsonify({"error": "illegal move"}), 400
    return jsonify(apply_step(action, session))

@app.route("/ai", methods=["POST"])
def ai():
  session = get_session()
  if session is None:
    return jsonify({"error": "unknown game"}), 404
  with session["lock"]:
    game = session["game"]
    player = session["player"]
    if game.gameOver or game.curr_player == session["human"]:
      return jsonify({"error": "not the AI's turn"}), 409
    return jsonify(apply_step(player.move(game), session))


def main():
  '''
  parser = argparse.ArgumentParser(description="Train the quantum Connect 4 network")
  parser.add_argument("--run", type=int, default=1, help="run folder to write to")
  parser.add_argument("--start_run", type=int, default=1, help="run folder to start from")
  parser.add_argument("--generations", type=int, default=50)
  parser.add_argument("--lr", type=float, default=1e-3)
  parser.add_argument("--games", type=int, default=50)
  parser.add_argument("--iterations", type=int, default=200)
  '''
  app.run(host = "0.0.0.0", port = 8080, use_reloader=False, debug = False)



if __name__ == "__main__":
  main()
