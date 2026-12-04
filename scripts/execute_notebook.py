"""Notebook'u proje dizininde çalıştırır; başarılı olunca çıktıları atomik kaydeder."""
import os
from pathlib import Path
import sys

import nbformat
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'teslim.ipynb'
notebook = nbformat.read(path, as_version=4)
# Kurulu başka bir Python yerine bu komutun çalıştığı ortamı kullan.
notebook.metadata.kernelspec = {
    'display_name': 'Python 3', 'language': 'python', 'name': 'python3',
}
client = NotebookClient(notebook, timeout=180, kernel_name='python3', resources={'metadata': {'path': str(ROOT)}})
client.create_kernel_manager()
client.km.kernel_spec.argv = [sys.executable, '-m', 'ipykernel_launcher', '-f', '{connection_file}']
client.execute()
temporary = path.with_suffix('.ipynb.tmp')
try:
    nbformat.write(notebook, temporary)
    os.replace(temporary, path)
finally:
    temporary.unlink(missing_ok=True)
print('Notebook başarıyla çalıştırıldı ve çıktıları kaydedildi.')
