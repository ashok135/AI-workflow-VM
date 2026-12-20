#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
BASE = Path("/data/workspace/youtube-manager")
SECRET = BASE / "client_secret.json"
TOKEN = BASE / "youtube_token.json"


def get_creds():
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN.write_text(creds.to_json())
    if not creds or not creds.valid:
        raise RuntimeError("Not authorized yet. Run --auth-url then --auth-code.")
    return creds


def main():
    p = argparse.ArgumentParser(description="Upload a video (and optional thumbnail) to YouTube.")
    p.add_argument("--auth-url", action="store_true", help="Print OAuth authorization URL")
    p.add_argument("--auth-code", help="Full redirect URL or authorization code")
    p.add_argument("--file", help="Path to the video file to upload")
    p.add_argument("--title", default="Untitled Video", help="Video title (max 100 chars)")
    p.add_argument("--description", default="", help="Video description")
    p.add_argument("--tags", default="", help="Comma-separated list of tags")
    p.add_argument(
        "--privacy",
        choices=["private", "unlisted", "public"],
        default="private",
        help="YouTube privacy status (default: private)",
    )
    p.add_argument(
        "--thumbnail",
        default=None,
        help="Optional path to custom thumbnail image (.jpg/.png) to set on the uploaded video",
    )
    p.add_argument("--tracker-id")
    args = p.parse_args()

    if args.auth_url:
        flow = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES, redirect_uri="http://localhost")
        url, _ = flow.authorization_url(prompt="consent", access_type="offline")
        (BASE / ".pkce_verifier").write_text(flow.code_verifier or "")
        print("AUTH_URL:", url)
        return

    if args.auth_code:
        code = args.auth_code.strip()
        if "code=" in code:
            from urllib.parse import urlparse, parse_qs
            code = parse_qs(urlparse(code).query)["code"][0]
        flow = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES, redirect_uri="http://localhost")
        v = BASE / ".pkce_verifier"
        if v.exists():
            flow.code_verifier = v.read_text().strip()
            v.unlink()
        flow.fetch_token(code=code)
        TOKEN.write_text(flow.credentials.to_json())
        TOKEN.chmod(0o600)
        print("TOKEN_SAVED:", TOKEN)
        return

    if not args.file:
        p.error("--file is required to upload")

    video_path = Path(args.file)
    if not video_path.is_file():
        p.error(f"--file does not exist: {video_path}")

    thumb_path = None
    if args.thumbnail:
        thumb_path = Path(args.thumbnail)
        if not thumb_path.is_file():
            p.error(f"--thumbnail does not exist: {thumb_path}")

    creds = get_creds()
    yt = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": args.title[:100],
            "description": args.description,
            "tags": [t.strip() for t in args.tags.split(",") if t.strip()],
            "categoryId": "22",
        },
        "status": {"privacyStatus": args.privacy},
    }
    media = MediaFileUpload(str(video_path), chunksize=4 * 1024 * 1024, resumable=True)
    import sheet_queue
    ticket = sheet_queue.reserve(yt,video_path,args.title,args.tracker_id)
    if ticket[2] in [r[0] for r in sheet_queue.read()[1:] if len(r)>7 and r[7].startswith('Preschool')]:
        body["status"]["selfDeclaredMadeForKids"]=True
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            print(f"UPLOAD: {int(status.progress() * 100)}%")

    video_id = resp["id"]
    print("UPLOADED_VIDEO_ID:", video_id)
    print("URL:", f"https://youtu.be/{video_id}")

    sheet_queue.finish(ticket,video_id)
    if thumb_path is not None:
        try:
            yt.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumb_path)),
            ).execute()
            print("THUMBNAIL_SET:", str(thumb_path))
        except Exception as exc:
            print("THUMBNAIL_WARN (video upload succeeded):", exc)


if __name__ == "__main__":
    main()
