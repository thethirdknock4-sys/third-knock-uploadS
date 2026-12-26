import os, json, glob, sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

DONE_FILE = "uploaded.json"


def load_done():
    if os.path.exists(DONE_FILE):
        with open(DONE_FILE) as f:
            return json.load(f)
    return []


def save_done(done):
    with open(DONE_FILE, "w") as f:
        json.dump(done, f, indent=2)


def read_text(txt_path):
    lines = open(txt_path, encoding="utf-8").read().split("\n")
    title = lines[0].strip()[:100]
    description = "\n".join(lines[1:]).strip()
    tags = [w[1:] for w in description.split() if w.startswith("#")]
    return title, description, tags


def upload_one(youtube, video):
    title, description, tags = read_text(video[:-4] + ".txt")
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": "24",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(video, mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print("Uploaded %d%%" % int(status.progress() * 100))
    print("Done. Video id:", response["id"])


def main():
    done = load_done()
    videos = sorted(glob.glob("*.mp4"))
    todo = [v for v in videos if v not in done and os.path.exists(v[:-4] + ".txt")]
    if not todo:
        print("Nothing new to upload.")
        return
    print("Videos to upload: %d" % len(todo))

    creds = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=creds)

    failed = False
    for video in todo:
        print("Uploading:", video)
        try:
            upload_one(youtube, video)
        except HttpError as e:
            # Most likely the daily YouTube upload limit. Stop and keep the rest for the next run.
            print("YouTube refused this upload, stopping. The rest stay queued:", e)
            failed = True
            break
        done.append(video)
        save_done(done)  # saved after every video so nothing is lost or repeated

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
