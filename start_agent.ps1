param(
  [string]$Server = "ws://127.0.0.1:10000"
)

python .\agent.py --server $Server
