# Quantum Connect 4

## Connect 4 with superposition, with an AlphaZero-style model

![Web image of the game](web/webImage.png)

## Rules:
The game functions the same as regular connect 4 with these changes:

1. On your turn you may place a real piece, 2 quantum pieces in any 2 columns with empty slots (even the same), or observe any quantum piece (even your opponents)
2. When you observe a piece, its partner disappears and pieces above the partner fall. The piece you observed becomes real
3. You win if you have 4 **real** pieces in a row
4. In the event that one turn causes both you and your opponent to get 4 in a rows, the game is a draw (even if you got more 4 in a rows). A draw also occurs with a full board and no 4 in a row

## Helpful Commands:
### Training: 
```
python3 train.py
```
#### Edits:
- config.py : 
  - TRAINING_RUN - continue training from here
  - RUN - Save to this RUN
  
