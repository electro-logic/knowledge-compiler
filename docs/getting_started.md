sudo apt update
sudo apt install python3-venv python3-pip -y
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
curl -fsSL https://ollama.com/install.sh | sh
python main.py --input dataset1 --model gemma4:e4b --embedding nomic-embed-text --threshold 0.70 --workers 1 --rebuild --queries questions.txt --glossary glossary1/0_glossary.md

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

nomic-embed-text
bge-m3

python export.py
python viewer.py

sudo systemctl stop ollama
OLLAMA_MODELS=/media/leonardo/2886B77386B7405C/Users/Leonardo/.ollama/models ollama serve
ollama pull nomic-embed-text
sudo systemctl start ollama