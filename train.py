import collections
import random
import time
import qc4.MCTS as MCTS
import qc4.az_MCTS as az_MCTS
import qc4.model as model
import qc4.selfplay as selfplay
import qc4.engine as engine
import torch
import pandas as pd
import pickle
import os
import config
import argparse
import json



def train_step(batch, net, optimizer):
  states, policies, outcomes = zip(*batch)
  states = torch.tensor(states, dtype=torch.float32)
  policies = torch.tensor(policies, dtype=torch.float32)
  outcomes = torch.tensor(outcomes, dtype=torch.float32)
  outcomes = outcomes.unsqueeze(1)
  policy, value = net(states)
  value_loss = ((value - outcomes) ** 2).mean()
  policy_loss = -(policies * torch.log_softmax(policy, dim = 1)).sum(dim = 1).mean()
  loss = value_loss + policy_loss
  optimizer.zero_grad()
  loss.backward()
  optimizer.step()
  return policy_loss.item(), value_loss.item()
  

def generation(net, optimizer, buffer, alpha, epsilon, iterations = 200, games = 25, steps = 200, count = 0, noise = False, run = 1, min_buffer = 5000):
  
  for i in range(games):
    buffer.extend(selfplay.self_play_game(net, iterations, noise = noise, alpha = alpha, epsilon = epsilon))
  with open(f"runs/run{run}/buffer_tmp.pkl", "wb") as f:
    pickle.dump(list(buffer), f)
  os.replace(f"runs/run{run}/buffer_tmp.pkl", f"runs/run{run}/buffer.pkl")
  policy_losses = []
  value_losses = []
  if len(buffer) >= min_buffer:
    for i in range(steps):
      policy_loss, value_loss = train_step(random.sample(buffer, min(64, len(buffer))), net, optimizer)
      policy_losses.append(policy_loss)
      value_losses.append(value_loss)

  loss_data = {
    "generation": count,
    "policy_loss_avg": sum(policy_losses) / len(policy_losses) if policy_losses else None,
    "value_losses_avg": sum(value_losses) / len(value_losses) if value_losses else None
  }
  torch.save(net.state_dict(), f"runs/run{run}/generations/gen_{count}.pt")
  torch.save(optimizer.state_dict(), f"runs/run{run}/optimizer.pt")
  print(f"generation {count} complete")
  return loss_data



def main():
  parser = argparse.ArgumentParser(description="Train the quantum Connect 4 network")
  parser.add_argument("--run", type=int, default=1, help="run folder to write to")
  parser.add_argument("--start_run", type=int, default=None, help="run folder to start from")
  parser.add_argument("--generations", type=int, default=50)
  parser.add_argument("--lr", type=float, default=1e-3)
  parser.add_argument("--games", type=int, default=50)
  parser.add_argument("--iterations", type=int, default=200)
  parser.add_argument("--steps", type=int, default=200)
  parser.add_argument("--noise", action=argparse.BooleanOptionalAction, default=True)
  parser.add_argument("--alpha", type=float, default=.2)
  parser.add_argument("--epsilon", type=float, default=.25)
  parser.add_argument("--fresh_buffer", action=argparse.BooleanOptionalAction, default=False)
  parser.add_argument("--fresh_optimizer", action=argparse.BooleanOptionalAction, default=False)
  parser.add_argument("--yes", action=argparse.BooleanOptionalAction, default=False)
  parser.add_argument("--start_gen", type=int, default = None)
  parser.add_argument("--min_buffer", type=int, default=5000)
  parser.add_argument("--buffer_size", type=int, default=20000)
  parser.add_argument("--channels", type=int, default=64)

  args = parser.parse_args()
  if args.min_buffer > args.buffer_size:
    raise SystemExit("--min_buffer can't be larger than --buffer_size")
  
  if os.path.isdir(f"runs/run{args.run}") and not args.yes:
    cont = input("Warning this could potentially overwrite existing generations, continue anyway? Type an explicit YES to continue ")
    if cont != "YES": return
  os.makedirs(f"runs/run{args.run}", exist_ok=True)
  os.makedirs(f"runs/run{args.run}/generations", exist_ok=True)
  start = time.perf_counter()
  net = model.Model(config.ROWS, config.COLS, args.channels)
  optimizer = torch.optim.Adam(net.parameters(), lr = args.lr)
  buffer = collections.deque(maxlen = args.buffer_size)
  rows = []
  if args.start_run is None:
    start_gen = 0
  else:
    generations = os.listdir(f"runs/run{args.start_run}/generations")
    numbers = [int(n.removeprefix("gen_").removesuffix(".pt"))
              for n in generations
              if n.startswith("gen_") and n.endswith(".pt")]
    if args.start_gen is not None:
      if not args.start_gen in numbers:
        raise SystemExit("--start_gen doesn't exist")
      
      start_gen = args.start_gen
    else:  start_gen = max(numbers, default=0)
  if (start_gen > 0):
    
    net.load_state_dict(torch.load(f"runs/run{args.start_run}/generations/gen_{start_gen}.pt"))
    if not args.fresh_optimizer:
      optimizer.load_state_dict(torch.load(f"runs/run{args.start_run}/optimizer.pt"))
    if not args.fresh_buffer:
      with open(f"runs/run{args.start_run}/buffer.pkl", "rb") as f:
        buffer = collections.deque(pickle.load(f), maxlen=args.buffer_size)
    rows = pd.read_csv(f"runs/run{args.start_run}/training_log.csv").to_dict("records")
    rows = [r for r in rows if r["generation"] <= start_gen]
  with open(f"runs/run{args.run}/config.json", "w") as f:
    json.dump(vars(args), f, indent=2)
  for i in range(start_gen, start_gen + args.generations):
    rows.append(generation(net = net, optimizer = optimizer, buffer = buffer, games = args.games, iterations= args.iterations, steps = args.steps, count = i + 1, noise = args.noise, alpha = args.alpha, epsilon = args.epsilon, run = args.run, min_buffer=args.min_buffer))
    pd.DataFrame(rows).to_csv(f"runs/run{args.run}/training_log.csv", index=False)
  

  
    
  
  print(time.perf_counter() - start)
  

if __name__ == "__main__":
  main()
