echo Install OLLAMA
irm https://ollama.com/install.ps1 | iex
ollama serve
hf auth login
python main.py --input dataset1 --model mistral-nemo:12b --workers 1 --rebuild --queries questions.txt

other models
llama3.2:3b
qwen3.5:9b
gemma4:e4b
qwen3.5:9b


python export.py
python viewer.py