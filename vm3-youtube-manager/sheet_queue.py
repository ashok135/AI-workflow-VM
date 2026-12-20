from pathlib import Path
import json,csv,sys,re,datetime as dt,hashlib,fcntl
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
base=Path('/data/workspace/youtube-manager')
csvpath=base/'context/content_tracker.csv'
sid=json.loads((base/'context/sheet_meta.json').read_text())['file_id']
api=build('sheets','v4',credentials=Credentials.from_authorized_user_file(str(base/'drive_token.json'))).spreadsheets().values()
def read():
    return api.get(spreadsheetId=sid,range='A:N').execute()['values']
def put(area,rows):
    api.update(spreadsheetId=sid,range=area,valueInputOption='RAW',body={'values':rows}).execute()
def mirror():
    rows=read()
    tmp=csvpath.with_suffix('.tmp')
    with tmp.open('w',newline='') as f:csv.writer(f).writerows(rows)
    tmp.replace(csvpath)
def key(s):
    return re.sub('[^a-z0-9]','',s.lower().split('—')[0].split('|')[0].split('#')[0])

def lock():
    handle=(base/'context/publish.lock').open('a')
    fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
    return handle

def due(now=None):
    now=now or dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30)))
    rows=read()
    seen=set()
    for row in rows[1:]:
        if len(row)>8 and row[8]!='Scheduled':
            seen.update(map(key,row[2:4]))
    for row in rows[1:]:
        if len(row)<12 or row[8]!='Scheduled' or row[9] or row[1]!=str(now.date()) or row[10]>now.strftime('%H:%M'):
            continue
        keys=set(map(key,row[2:4]))
        if '' not in keys and not keys & seen:
            seen.update(keys)
            yield dict(zip(rows[0],row))

def reserve(yt,path,title,requested=None):
    guard=lock()
    rows=read()
    matches=[r for r in rows[1:] if r[0]==requested] if requested else [r for r in rows[1:] if key(title)==key(r[3])]
    if len(matches)!=1: raise ValueError('Specify a unique --tracker-id matching the Sheet')
    row=matches[0]
    if row[8]!='Scheduled' or (len(row)>9 and row[9]) or key(title)!=key(row[3]):
        raise ValueError('Not scheduled, title mismatch or already uploaded')
    if not any(d['ID']==row[0] for d in due()):
        raise ValueError('Not due or duplicate topic')
    uploads=yt.channels().list(part='contentDetails',mine=True).execute()['items'][0]['contentDetails']['relatedPlaylists']['uploads']
    req=yt.playlistItems().list(playlistId=uploads,part='snippet',maxResults=50)
    while req:
        response=req.execute()
        for item in response['items']:
            if key(item['snippet']['title']) in {key(row[2]),key(title)}:
                raise ValueError('Title already on YouTube')
        req=yt.playlistItems().list_next(req,response)
    digest=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''):digest.update(chunk)
    receipt=base/'context'/('upload-'+digest.hexdigest()+'.json')
    with receipt.open('x') as f:json.dump({'id':row[0],'state':'uploading'},f)
    pos=rows.index(row)+1
    put(f'I{pos}',[['Uploading']])
    return guard,receipt,row[0]

def finish(ticket,video_id):
    guard,receipt,job=ticket
    url='https://youtu.be/'+video_id
    receipt.write_text(json.dumps({'id':job,'url':url}))
    rows=read()
    pos,=[i for i,r in enumerate(rows,1) if r and r[0]==job]
    put(f'I{pos}:J{pos}',[['Uploaded',url]])
    mirror()
    guard.close()

if __name__=='__main__':
    print(json.dumps(list(due()),ensure_ascii=False))
