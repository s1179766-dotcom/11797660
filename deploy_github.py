#!/usr/bin/env python3
"""把 eportfolio-site 推送到 GitHub 并开启 Pages。

用法:
    python3 deploy_github.py <TOKEN> [repo_name]
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = "https://api.github.com"
SITE = "/Users/zhangcan/WorkBuddy/2026-12-02-00-49-23/eportfolio-site"
REPO_DEFAULT = "s1179766"


def call(method, path, token, body=None):
    url = API + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "eportfolio-deploy")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"message": raw}


def sh(args, cwd=SITE):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"{' '.join(args)}\n{p.stdout}\n{p.stderr}")
    return p.stdout


def main():
    if len(sys.argv) < 2:
        print("need token")
        return 2
    token = sys.argv[1].strip()
    repo = sys.argv[2] if len(sys.argv) > 2 else REPO_DEFAULT

    code, me = call("GET", "/user", token)
    if code != 200:
        print("AUTH_FAILED", code, me.get("message"))
        return 2
    owner = me["login"]
    print("owner:", owner)

    # 1. 仓库
    code, info = call("GET", f"/repos/{owner}/{repo}", token)
    if code == 200:
        print("repo exists:", info["html_url"])
    else:
        code, info = call("POST", "/user/repos", token, {
            "name": repo,
            "description": "Digital ePortfolio",
            "private": False,
            "has_issues": False,
            "has_wiki": False,
        })
        if code not in (200, 201):
            print("REPO_FAILED", code, info.get("message"))
            return 3
        print("repo created:", info["html_url"])

    # 2. 推送
    if not os.path.isdir(os.path.join(SITE, ".git")):
        sh(["git", "init", "-q"])
        sh(["git", "branch", "-M", "main"])
    sh(["git", "config", "user.name", "Zhang Can"])
    sh(["git", "config", "user.email", f"{owner}@users.noreply.github.com"])
    sh(["git", "add", "-A"])
    has_commits = subprocess.run(["git", "rev-parse", "--verify", "HEAD"],
                                 cwd=SITE, capture_output=True).returncode == 0
    if not has_commits:
        sh(["git", "commit", "-q", "-m", "ePortfolio: four chapters"])
    remote = f"https://{owner}:{token}@github.com/{owner}/{repo}.git"
    r = subprocess.run(["git", "remote", "get-url", "origin"], cwd=SITE, capture_output=True)
    if r.returncode == 0:
        sh(["git", "remote", "set-url", "origin", remote])
    else:
        sh(["git", "remote", "add", "origin", remote])
    sh(["git", "push", "-q", "-f", "origin", "main"])
    print("pushed")

    # 3. Pages
    code, pg = call("GET", f"/repos/{owner}/{repo}/pages", token)
    if code == 200:
        print("pages already on:", pg.get("html_url"))
    else:
        code, pg = call("POST", f"/repos/{owner}/{repo}/pages", token,
                        {"source": {"branch": "main", "path": "/"}})
        if code in (200, 201):
            print("pages enabled:", pg.get("html_url"))
        else:
            print("PAGES_FAILED", code, pg.get("message"))
            print("FALLBACK: 手动开启 Settings > Pages > Source: Deploy from a branch > main / (root)")
            return 4

    url = f"https://{owner}.github.io/{repo}/"
    print("URL:", url)
    # 4. 等构建
    for i in range(30):
        time.sleep(8)
        code, pg = call("GET", f"/repos/{owner}/{repo}/pages", token)
        st = pg.get("status")
        print(f"  [{i}] status={st}")
        if st in ("built", None) and pg.get("html_url"):
            if st == "built":
                break
    print("DONE", url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
