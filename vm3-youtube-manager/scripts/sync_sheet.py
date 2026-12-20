import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sheet_queue import mirror,sid
mirror()
print('SHEET_ID:',sid)
print('SHEET_URL: https://docs.google.com/spreadsheets/d/'+sid+'/edit')
