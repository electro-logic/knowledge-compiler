How to compile on Ubuntu
sudo apt update
sudo apt install python3-venv python3-pip -y
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
curl -fsSL https://ollama.com/install.sh | sh

python main.py --input dataset1 --model qwen2.5-coder:7b --embedding nomic-embed-text --threshold 0.70 --workers 1 --rebuild --queries questions.txt --glossary glossary1/glossary.md

python viewer.py
python export.py