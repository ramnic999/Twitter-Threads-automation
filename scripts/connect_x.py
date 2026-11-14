"""Connects an X account (e.g. @mikeycalis) to the app, using X's PIN login.

The app can live in a different developer account (where the credits are);
this gives it permission to post as the account that authorizes it.

Step 1:  python scripts/connect_x.py start
         -> prints a link. Open it, log in as the account that should post, click Authorize, copy the PIN.
Step 2:  python scripts/connect_x.py finish <PIN>
         -> saves X_ACCESS_TOKEN and X_ACCESS_TOKEN_SECRET into GitHub Secrets. They are never printed.

Needs the secrets X_API_KEY, X_API_SECRET and GH_PAT (a GitHub token allowed to write secrets).
"""

import os
import subprocess
import sys
from urllib.parse import parse_qs

from requests_oauthlib import OAuth1Session

REPO = os.environ.get("GITHUB_REPOSITORY", "ramnic999/Twitter-Threads-automation")
ACCOUNT = os.environ.get("X_ACCOUNT", "mikeycalis")


def save_secret(name: str, value: str) -> None:
    # Value goes in through stdin, so it never appears in logs or the process list.
    subprocess.run(["gh", "secret", "set", name, "--repo", REPO],
                   input=value.encode(), check=True,
                   env={**os.environ, "GH_TOKEN": os.environ["GH_PAT"]})


def consumer():
    return os.environ["X_API_KEY"].strip(), os.environ["X_API_SECRET"].strip()


def start():
    key, secret = consumer()
    session = OAuth1Session(key, client_secret=secret, callback_uri="oob")
    r = session.post("https://api.x.com/oauth/request_token", timeout=30)
    if not r.ok:
        sys.exit(f"X refused to start the login ({r.status_code}): {r.text[:300]}")
    data = parse_qs(r.text)
    token, token_secret = data["oauth_token"][0], data["oauth_token_secret"][0]
    # Keep the temporary login ticket for step 2 (expires in a few minutes anyway).
    save_secret("X_REQUEST_TOKEN", token)
    save_secret("X_REQUEST_TOKEN_SECRET", token_secret)
    url = f"https://api.x.com/oauth/authorize?oauth_token={token}&force_login=true&screen_name={ACCOUNT}"
    print("\nOPEN THIS LINK, log in as @" + ACCOUNT + ", click Authorize, and copy the PIN:\n")
    print(url + "\n")
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(f"## Connect @{ACCOUNT}\n\n1. Open: {url}\n2. Log in as @{ACCOUNT}, click **Authorize**\n"
                    "3. Copy the PIN and run this workflow again with the PIN filled in.\n")


def finish(pin: str):
    key, secret = consumer()
    session = OAuth1Session(key, client_secret=secret,
                            resource_owner_key=os.environ["X_REQUEST_TOKEN"].strip(),
                            resource_owner_secret=os.environ["X_REQUEST_TOKEN_SECRET"].strip(),
                            verifier=pin.strip())
    r = session.post("https://api.x.com/oauth/access_token", timeout=30)
    if not r.ok:
        sys.exit(f"X refused the PIN ({r.status_code}): {r.text[:300]}\n"
                 "The PIN expires after a few minutes. Run step 1 again for a fresh link.")
    data = parse_qs(r.text)
    screen_name = data.get("screen_name", ["?"])[0]
    if screen_name.lower() != ACCOUNT.lower():
        sys.exit(f"You authorized @{screen_name}, not @{ACCOUNT}. Nothing was saved. "
                 f"Run step 1 again and log in as @{ACCOUNT}.")
    save_secret("X_ACCESS_TOKEN", data["oauth_token"][0])
    save_secret("X_ACCESS_TOKEN_SECRET", data["oauth_token_secret"][0])
    print(f"Done: the app can now post as @{screen_name}. Keys saved to GitHub Secrets.")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "finish" and sys.argv[2].strip():
        finish(sys.argv[2])
    else:
        start()
