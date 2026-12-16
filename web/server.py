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

MAX_MOVES = 300
CHANNELS = 128
net = model.Model(config.ROWS, config.COLS, CHANNELS)
net.load_state_dict(torch.load("models/gen_400.pt", map_location = "cpu"))
#net = players.load_generation(1, 200)
temperature = .5
first_moves = 6
torch.set_num_threads(1)

def rebuild(data):
  human = data.get("human")
  moves = data.get("moves")
  if human not in (1, -1) or not isinstance(moves, list) or len(moves) > MAX_MOVES:
    raise ValueError("bad request")
  game = engine.Game()
  ai_moves = 0
  for m in moves:
    if not isinstance(m, int) or m not in game.legal_moves():
      raise ValueError("illegal move in history")
    if game.curr_player != human:
      ai_moves += 1
    game.apply(m)
  return game, human, ai_moves

def to_action(move):
  if move["observe"]:
    return (move["Row"] + 1) * config.COLS + move["Col"][0]
  if len(move["Col"]) == 1:
    return move["Col"][0]
  a, b = sorted(move["Col"])
  return config.COLS + config.ROWS * config.COLS + a * config.COLS - a * (a - 1) // 2 + (b - a)


def snapshot(game):
  return {
    "owner_board": game.owner_board,
    "ghost_board": game.ghost_board,
    "curr_player": game.curr_player,
    "gameOver": game.gameOver,
    "winner": game.winner,
    "legal_moves": game.legal_moves(),
  }



def apply_step(action, game):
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

@app.route("/")
def index():
  return app.send_static_file("layout.html")

@app.route("/new", methods=["POST"])
def new():
  return jsonify({"state": snapshot(engine.Game())})
  

@app.route("/move", methods=["POST"])
def move():
  data = request.get_json()
  try:
    game, human, _ = rebuild(data)
    move = to_action(data["move"])
  except (ValueError, KeyError, TypeError, IndexError):
    return jsonify({"error": "bad request"}), 400

  if game.gameOver or game.curr_player != human:
    return jsonify({"error": "not your turn"}), 409
  if move not in game.legal_moves():
    return jsonify({"error": "illegal move"}), 400
  step = apply_step(move, game)
  step["action"] = move
  return jsonify(step)

@app.route("/ai", methods=["POST"])
def ai():
  try:
    game, human, ai_moves = rebuild(request.get_json())
  except (ValueError, KeyError, TypeError):
    return jsonify({"error": "bad request"}), 400
  if game.gameOver or game.curr_player == human:
    return jsonify({"error": "not the AI's turn"}), 409

  
  player = players.NetworkPlayer(net, 500, temperature, first_moves)
  if ai_moves == 0:
    rand = players.RandomPlayer()
    action = rand.move(game)
  else:
    action = player.move(game)
  step = apply_step(action, game)
  step["action"] = action
  return jsonify(step)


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
