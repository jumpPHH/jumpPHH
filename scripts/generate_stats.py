#!/usr/bin/env python3
"""프로필 통계 그림 두 장(assets/stats.svg · assets/langs.svg)을 GitHub API 로 만든다.

- 표준 라이브러리만 쓴다. 외부 서비스(github-readme-stats 같은 곳)에 기대지 않는다.
- 공개 저장소 기준이다. 비공개 저장소 · 비공개 기여는 세지 않는다(기본 토큰으로는 볼 수 없다).
- API 가 실패하면 기존 그림을 건드리지 않고 오류로 끝난다. 값이 같으면 파일을 다시 쓰지 않는다(불필요한 커밋 방지).

환경변수: PROFILE_USER(기본 jumpPHH) · GITHUB_TOKEN(없어도 되지만 호출 한도가 낮다) · EXCLUDE_REPOS(언어 집계에서 뺄 저장소, 쉼표) · OUT_DIR(기본 assets)
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("PROFILE_USER") or "jumpPHH"
GH_AUTH = os.environ.get("GITHUB_TOKEN", "")
EXCLUDE = {x.strip() for x in os.environ.get("EXCLUDE_REPOS", "Face-Transfer-Application").split(",") if x.strip()}
OUT = os.environ.get("OUT_DIR", "assets")

BG, BORDER, TITLE, TEXT, MUTED, ACCENT = "#20232a", "#2f3541", "#58A6FF", "#ffffff", "#9aa6b8", "#58A6FF"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
LANG_COLORS = {
    "Java": "#b07219", "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "Python": "#3572A5", "HTML": "#e34c26", "CSS": "#563d7c",
    "SCSS": "#c6538c", "Shell": "#89e051", "Batchfile": "#C1F12E", "PowerShell": "#5391FE", "Vue": "#41b883", "Kotlin": "#A97BFF",
    "Dockerfile": "#384d54", "PLpgSQL": "#336790", "PLSQL": "#dad8d8", "C": "#555555", "C++": "#f34b7d", "C#": "#178600", "Go": "#00ADD8",
    "Swift": "#F05138", "Dart": "#00B4AB", "Jupyter Notebook": "#DA5B0B", "XSLT": "#EB8CEB", "Groovy": "#4298b8", "Makefile": "#427819",
}


def get(path, **params):
    url = "https://api.github.com" + path + ("?" + urllib.parse.urlencode(params) if params else "")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-stats-generator", "X-GitHub-Api-Version": "2022-11-28"}
    if GH_AUTH:
        headers["Authorization"] = "Bearer " + GH_AUTH
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def collect():
    user = get("/users/" + USER)
    repos, page = [], 1
    while True:                                  # /users/{u}/repos 는 공개 저장소만 돌려 준다
        chunk = get("/users/%s/repos" % USER, per_page=100, page=page, type="owner")
        repos += chunk
        if len(chunk) < 100:
            break
        page += 1
    own = [r for r in repos if not r.get("fork")]
    langs = {}
    for r in own:
        if r["name"] in EXCLUDE:
            continue
        for k, v in get("/repos/%s/%s/languages" % (USER, r["name"])).items():
            langs[k] = langs.get(k, 0) + v
    q = lambda extra: get("/search/issues", q="author:%s %s" % (USER, extra), per_page=1)["total_count"]
    return {
        "name": user.get("name") or USER,
        "stars": sum(r.get("stargazers_count", 0) for r in own),
        "commits": get("/search/commits", q="author:" + USER, per_page=1)["total_count"],
        "prs": q("type:pr"),
        "issues": q("type:issue"),
        "repos": user.get("public_repos", len(repos)),
        "followers": user.get("followers", 0),
        "langs": sorted(langs.items(), key=lambda kv: -kv[1]),
    }


def card(width, height, title, body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">\n'
            '  <rect x="0.5" y="0.5" rx="8" width="%d" height="%d" fill="%s" stroke="%s"/>\n'
            '  <text x="24" y="34" font-family="%s" font-size="17" font-weight="700" fill="%s">%s</text>\n%s</svg>\n'
            % (width, height, width, height, escape(title), width - 1, height - 1, BG, BORDER, FONT, TITLE, escape(title), body))


def stats_svg(d):
    rows = [("Total Stars Earned", d["stars"]), ("Total Commits (public)", d["commits"]), ("Total PRs", d["prs"]),
            ("Total Issues", d["issues"]), ("Public Repos", d["repos"]), ("Followers", d["followers"])]
    body = ""
    for i, (label, value) in enumerate(rows):
        y = 66 + i * 21
        body += ('  <circle cx="30" cy="%d" r="4" fill="%s"/>\n'
                 '  <text x="44" y="%d" font-family="%s" font-size="13.5" fill="%s">%s</text>\n'
                 '  <text x="360" y="%d" font-family="%s" font-size="13.5" font-weight="700" fill="%s" text-anchor="end">%s</text>\n'
                 % (y - 4, ACCENT, y, FONT, TEXT, escape(label), y, FONT, TEXT, "{:,}".format(value)))
    return card(380, 190, "%s's GitHub Stats" % d["name"], body)


def langs_svg(d):
    top = d["langs"][:8]
    total = sum(v for _, v in top) or 1
    body, x = "", 24.0
    bar_w = 252.0
    for k, v in top:                              # 가로 막대: 언어별 비율
        w = bar_w * v / total
        body += '  <rect x="%.1f" y="50" width="%.1f" height="9" fill="%s"/>\n' % (x, max(w - 1, 0.5), LANG_COLORS.get(k, "#8b949e"))
        x += w
    for i, (k, v) in enumerate(top):              # 범례: 두 줄 · 두 열
        col, row = i % 2, i // 2
        cx, cy = 24 + col * 130, 84 + row * 22
        body += ('  <circle cx="%d" cy="%d" r="5" fill="%s"/>\n'
                 '  <text x="%d" y="%d" font-family="%s" font-size="12" fill="%s">%s <tspan fill="%s">%.1f%%</tspan></text>\n'
                 % (cx + 5, cy - 4, LANG_COLORS.get(k, "#8b949e"), cx + 16, cy, FONT, TEXT, escape(k), MUTED, 100.0 * v / total))
    if not top:
        body += '  <text x="24" y="90" font-family="%s" font-size="13" fill="%s">No public code yet</text>\n' % (FONT, MUTED)
    return card(300, 190, "Most Used Languages", body)


def write_if_changed(path, text):
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old == text:
        return False
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return True


def main():
    try:
        d = collect()
    except Exception as e:                        # 실패하면 기존 그림을 그대로 둔다
        print("통계를 가져오지 못했습니다: %r" % (e,), file=sys.stderr)
        return 1
    os.makedirs(OUT, exist_ok=True)
    changed = [n for n, t in (("stats.svg", stats_svg(d)), ("langs.svg", langs_svg(d))) if write_if_changed(os.path.join(OUT, n), t)]
    print("사용자 %s · 저장소 %d · 별 %d · 커밋 %d · PR %d · 이슈 %d · 언어 %d종" % (USER, d["repos"], d["stars"], d["commits"], d["prs"], d["issues"], len(d["langs"])))
    print("바뀐 파일: %s" % (", ".join(changed) or "없음"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
