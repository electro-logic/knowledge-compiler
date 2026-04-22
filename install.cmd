echo Install Python dependencies
pip install qdrant-client sentence-transformers pydantic pdfplumber requests numpy networkx pyvis
echo Install OLLAMA
irm https://ollama.com/install.ps1 | iex
ollama serve
ollama pull qwen3.5:9b
echo Test run
REM python main.py --input fpga_test.txt --provider ollama --model qwen3.5:9b
hf auth login
export TOKENIZERS_PARALLELISM=false
python main.py --input fpga_test.pdf --provider ollama --model qwen3.5:9b