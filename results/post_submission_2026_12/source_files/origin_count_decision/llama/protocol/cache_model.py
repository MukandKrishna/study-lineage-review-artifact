"""Explicit authorized snapshot download only. No inference."""
import os,json,pathlib
for k in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE'):os.environ.pop(k,None)
from huggingface_hub import snapshot_download
m=json.loads((pathlib.Path(__file__).resolve().parent/'model_config.json').read_text())
print(snapshot_download(repo_id=m['model_id'],revision=m['revision'],ignore_patterns=['*.gguf','*.h5','*.msgpack','*.ot','*.bin']))
