param([string]$prefix)
@'
import sys,nbformat
from pathlib import Path
from nbclient import NotebookClient
p=next(Path('notebooks').glob(sys.argv[1]+'*.ipynb'))
nb=nbformat.read(p,4)
def saved(cell,cell_index,**kw):
    nbformat.write(nb,p)
    print('Executed cell',cell_index,flush=True)
NotebookClient(nb,timeout=1800,on_cell_executed=saved).execute()
nbformat.validate(nb)
nbformat.write(nb,p)
'@ | & .\.venv\Scripts\python.exe - $prefix
exit $LASTEXITCODE
