"""Threads token helper.

  python scripts/threads_token.py link            -> prints the login link (step 1 of connecting)
  python scripts/threads_token.py connect <CODE>  -> turns the code from the link into a 60-day token
                                                     and saves it to the THREADS_ACCESS_TOKEN secret
  python scripts/threads_token.py refresh         -> renews THREADS_ACCESS_TOKEN for another 60 days
                                                     (runs automatically every week)

The token is never printed. It is saved straight into GitHub Secrets using GH_PAT.
Needs secrets: THREADS_APP_ID, THREADS_APP_SECRET (for link/connect), GH_PAT.
"""

import os
import subprocess
import sys
from urllib.parse import urlencode, urlparse, parse_qs

import requests

REPO = os.environ.get("GITHUB_REPOSITORY", "ramnic999/Twitter-Threads-automation")
REDIRECT_URI = f"https://github.com/{REPO}"  # must also be added in the Meta app's Threads settings
GRAPH = "https://graph.threads.net"


def save_secret(name: str, value: str) -> None:
    subprocess.run(["gh", "secret", "set", name, "--repo", REPO],
                   input=value.encode(), check=True,
                   env={**os.environ, "GH_TOKEN": os.environ["GH_PAT"]})


def username(token: str) -> str:
    r = requests.get(f"{GRAPH}/v1.0/me", params={"fields": "username", "access_token": token}, timeout=30)
    return r.json().get("username", "?") if r.ok else "?"


def link():
    params = {
        "client_id": os.environ["THREADS_APP_ID"].strip(),
        "redirect_uri": REDIRECT_URI,
        "scope": "threads_basic,threads_content_publish,threads_manage_insights",
        "response_type": "code",
    }
    url = "https://threads.net/oauth/authorize?" + urlencode(params)
    # GitHub hides secret values in logs, which would hide the (not secret) app ID in the link.
    # Writing its digits %-encoded keeps the link working and visible.
    app_id = params["client_id"]
    url = url.replace(f"client_id={app_id}", "client_id=" + "".join(f"%{ord(c):02X}" for c in app_id))
    print("\nOPEN THIS LINK, log in as mikeycalis, click Allow:\n\n" + url + "\n")
    print("You'll land on the GitHub page. Copy the whole address from the address bar.")


def connect(code_or_url: str):
    code = code_or_url.strip()
    if code.startswith("http"):  # user pasted the whole address
        code = parse_qs(urlparse(code).query).get("code", [""])[0]
    code = code.split("#")[0]
    app_id, app_secret = os.environ["THREADS_APP_ID"].strip(), os.environ["THREADS_APP_SECRET"].strip()
    r = requests.post(f"{GRAPH}/oauth/access_token", timeout=30, data={
        "client_id": app_id, "client_secret": app_secret, "grant_type": "authorization_code",
        "redirect_uri": REDIRECT_URI, "code": code})
    if not r.ok:
        sys.exit(f"Threads refused the code ({r.status_code}): {r.text[:300]}\n"
                 "Codes expire quickly and work once. Open the link again for a fresh one.")
    short = r.json()["access_token"]
    r = requests.get(f"{GRAPH}/access_token", timeout=30, params={
        "grant_type": "th_exchange_token", "client_secret": app_secret, "access_token": short})
    if not r.ok:
        sys.exit(f"Could not turn it into a 60-day token ({r.status_code}): {r.text[:300]}")
    token = r.json()["access_token"]
    save_secret("THREADS_ACCESS_TOKEN", token)
    print(f"Done: connected @{username(token)}. Token saved (valid 60 days, renewed automatically).")


def refresh():
    token = os.environ.get("THREADS_ACCESS_TOKEN", "").strip()
    if not token:
        print("No Threads token yet. Nothing to refresh.")
        return
    r = requests.get(f"{GRAPH}/refresh_access_token", timeout=30, params={
        "grant_type": "th_refresh_token", "access_token": token})
    if not r.ok:
        sys.exit(f"Threads token could not be renewed ({r.status_code}): {r.text[:300]}\n"
                 "If it already expired, connect Threads again (see README).")
    data = r.json()
    save_secret("THREADS_ACCESS_TOKEN", data["access_token"])
    days = int(data.get("expires_in", 0)) // 86400
    print(f"Threads token renewed for @{username(data['access_token'])}, valid for {days} more days.")


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "refresh"
    if action == "link":
        link()
    elif action == "connect":
        connect(sys.argv[2] if len(sys.argv) > 2 else "")
    else:
        refresh()
