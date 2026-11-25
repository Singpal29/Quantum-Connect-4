import argparse

import config
import qc4.players as players
import qc4.engine as engine
from flask import Flask, request, jsonify


net = players.load_generation(1, 200)
player = players.NetworkPlayer(net, 500, .5, 6)
game = engine.Game()
human = 1


def snapshot():
  return {
      "owner_board": game.owner_board,
      "ghost_board": game.ghost_board,
      "curr_player": game.curr_player,
      "gameOver": game.gameOver,
      "winner": game.winner,
      "legal_moves": game.legal_moves(),
  }


def apply_step(action):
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

  step["state"] = snapshot()
  return step


app = Flask(__name__, static_folder=".", static_url_path="")

@app.route("/")
def index():
  return app.send_static_file("layout.html")

@app.route("/new", methods=["POST"])
def new():
  global game, human
  game = engine.Game()
  data = request.get_json()
  human = 1 if data["human_first"] else -1
  player.reset()
  return jsonify({"state": snapshot()})

@app.route("/move", methods=["POST"])
def move():
  if game.gameOver or game.curr_player != human:
    return jsonify({"error": "not your turn"}), 409
  data = request.get_json()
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
  return jsonify(apply_step(action))

@app.route("/ai", methods=["POST"])
def ai():
  if game.gameOver or game.curr_player == human:
    return jsonify({"error": "not the AI's turn"}), 409
  return jsonify(apply_step(player.move(game)))


def main():
  parser = argparse.ArgumentParser(description="Train the quantum Connect 4 network")
  parser.add_argument("--run", type=int, default=1, help="run folder to write to")
  parser.add_argument("--start_run", type=int, default=1, help="run folder to start from")
  parser.add_argument("--generations", type=int, default=50)
  parser.add_argument("--lr", type=float, default=1e-3)
  parser.add_argument("--games", type=int, default=50)
  parser.add_argument("--iterations", type=int, default=200)
  
  app.run(use_reloader=False, debug = False)



if __name__ == "__main__":
  main()
