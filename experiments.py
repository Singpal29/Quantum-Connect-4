import argparse
import random

import pandas as pd
import qc4.az_MCTS as az_MCTS
import qc4.model as model
import torch
import qc4.selfplay as selfplay
import config
import time
import qc4.players as players
import qc4.arena as arena
import qc4.engine as engine


def first_player_wins(output_file, run = 1, start = 10, end = 200, step = 10, iterations = 100, games = 100, opening_moves = 6):
  start_time = time.perf_counter()
  net = model.Model(config.ROWS, config.COLS)
  df = pd.DataFrame()
  for i in range(start, end + 1, step):
    print(f"Generation {i}")
    
    net = players.load_generation(run, i)
    first_player = players.NetworkPlayer(net, iterations)
    second_player = players.NetworkPlayer(net, iterations)
    
    #{"a_first": p1_first[0], "a_second": p2_first[0], "b_first": p2_first[1], "b_second": p1_first[1], "draws": draws}
    examples = arena.play_match(first_player, second_player, games, False, False, opening_moves=opening_moves)
    
    print(examples["a_first"])
    print(examples["draws"])
    print(examples["b_second"])
    print(time.perf_counter() - start_time)
    df = pd.concat([df, pd.DataFrame([{
      "Generation": i,
      "First Player": examples["a_first"],
      "Draws": examples["draws"],
      "Second Player": examples["b_second"]
    }])], ignore_index=True)
    
    df.to_csv(f"results/{output_file}", index = False)
      

def main():
  
  common = argparse.ArgumentParser(add_help=False)
  common.add_argument("--run", type=int, default=1)
  common.add_argument("--games", type=int, default=100)
  common.add_argument("--iterations", type=int, default=500)
  common.add_argument("--opening_moves", type=int, default=6)

  parser = argparse.ArgumentParser(description="Quantum Connect 4 experiments")
  sub = parser.add_subparsers(dest="experiment", required=True)

  g = sub.add_parser("gen_v_gen", parents=[common])
  g.add_argument("--gen_a", type=int, required=True)
  g.add_argument("--gen_b", type=int, required=True)
  g.add_argument("--run_b", type=int, default=None)
  

  f = sub.add_parser("first_player", parents=[common])
  f.add_argument("--start", type=int, default=10)
  f.add_argument("--end", type=int, default=200)
  f.add_argument("--step", type=int, default=10)
  f.add_argument("--output", type=str, default="first_player.csv")

  s = sub.add_parser("start_value", parents=[common])
  s.add_argument("--start", type=int, required = True)
  s.add_argument("--step", type=int, default=1)
  s.add_argument("--end", type=int, default=200)

  d = sub.add_parser("draw_type", parents=[common])
  d.add_argument("--start", type=int, required = True)
  d.add_argument("--step", type=int, default=10)
  d.add_argument("--end", type=int, default=200)
  args = parser.parse_args()

  match args.experiment:
    case "gen_v_gen":
      gen_v_gen(args.gen_a, args.gen_b, args.iterations, args.games, args.run, args.run_b, args.opening_moves)
    case "first_player":
      first_player_wins(args.output, args.run, args.start, args.end, args.step, args.iterations, args.games, args.opening_moves)
    case "start_value":
      start_value(args.run, args.start, args.end, args.step)
    case "draw_type":
      draw_type(args.run, args.start, args.end, args.step, args.games, args.iterations, args.opening_moves)

  
  
  
def gen_v_gen(gen_count1, gen_count2, iterations = 500, games = 100, run1 = 1, run2 = 1, opening_moves = 6):
  print(f"Generation {gen_count1} vs Generation {gen_count2}")
  net1 = players.load_generation(run1, gen_count1)
  net2 = players.load_generation(run2, gen_count2)
  player1 = players.NetworkPlayer(net1, iterations)
  player2 = players.NetworkPlayer(net2, iterations)
  
  row = arena.play_match(player1, player2, games, True, False, opening_moves=opening_moves)
  try:
    df = pd.read_csv(f"results/gen{gen_count1}({run1})_v_gen{gen_count2}({run2}).csv")
  except FileNotFoundError:
    df = pd.DataFrame()
  
  new_row = pd.DataFrame([{
    "Generation 1": gen_count1,
    "Generation 2": gen_count2,
    "Gen 1 First": row["a_first"],
    "Gen 1 Second": row["a_second"],
    "Gen 2 First": row["b_first"],
    "Gen 2 Second": row["b_second"],
    "Draws": row["draws"]
  }])
  print(f"Generation 1: {gen_count2}")
  print(f"Generation 2: {gen_count1}")
  
  df = pd.concat([new_row, df], ignore_index=True)
  df.to_csv(f"results/gen{gen_count1}({run1})_v_gen{gen_count2}({run2}).csv", index = False)
  return df
  
def start_value(run = 1, start = 1, end = 200, step = 1):
  try:
    df = pd.read_csv(f"results/start_value_run{run}.csv")
  except FileNotFoundError:
    df = pd.DataFrame(columns = ["Generation", "Value"])
  for gen in range(start, end + 1, step):
    net = players.load_generation(run, gen)
    _, value = az_MCTS.Node(engine.Game()).evaluate(net)
    df = pd.concat([df, pd.DataFrame({"Generation" : [gen], "Value" : [value]})], ignore_index=True)
  df.to_csv(f"results/start_value_run{run}.csv", index=False)
  
def draw_type(run = 1, start = 1, end = 200, step = 10, games = 100, iterations = 200, opening_moves = 6):
  try:
    df = pd.read_csv(f"results/draw_type_run{run}.csv")
  except FileNotFoundError:
    df = pd.DataFrame()
  
  
  for gen in range(start, end, step):
    full_board = 0
    multi_win = 0
    net = players.load_generation(run, gen)
    player1 = players.NetworkPlayer(net, iterations=iterations)
    player2 = players.NetworkPlayer(net, iterations=iterations)
    for i in range(games):
      temp = engine.Game()
      opening = []
      for j in range(opening_moves):
        move_choice = random.choice(temp.legal_moves())
        temp.apply(move_choice)
        opening.append(move_choice)
      winner, moves = arena.play_game(player1, player2, False, opening)
      if winner == 2: 
        if config.COLS <= moves[-1] < config.COLS * config.ROWS + config.COLS:
          multi_win += 1
        else:
          full_board += 1
    print(f"Gen {gen} complete")
    df = pd.concat([df, pd.DataFrame([{"Generation" : gen, "Full Board Draw" : full_board, "Multi Win" : multi_win}])], ignore_index=True)
  df.to_csv(f"results/draw_type_run{run}.csv", index = False)
  






if __name__ == "__main__":
  main()

