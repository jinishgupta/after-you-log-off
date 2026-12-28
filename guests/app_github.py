"""GitHub guest. Reads commits from the listed repos and nothing else."""
import re

from common import card, local
from gateway import GatewayError, call, call_json


def theirs(commit, me):
    """Shared repos hold other people's commits. GitHub links a commit to an account only if it knows
    the email used, so names the owner commits under count too."""
    login, names = me.get("github_author"), me.get("github_names", [])
    if not login:
        return True
    return (commit.get("author") or {}).get("login", "").lower() == login.lower() \
        or commit["commit"]["author"]["name"].lower() in {n.lower() for n in names}


def facts(me):
    out = []
    for full in me["github_repos"]:
        name = full.split("/")[-1]
        commits = [c for c in call_json("github", f"/repos/{full}/commits?per_page=100") if theirs(c, me)]
        cards = []
        for c in commits:
            message = re.sub(r"\s+", " ", c["commit"]["message"].split("\n")[0])[:80]
            when = local(c["commit"]["author"]["date"], me["utc_offset"])
            cards.append(card(f"gh-{name}-{c['sha'][:7]}", "github", "commit", when,
                              f'Commit to {name}: "{message}"', c["html_url"], repo=name, message=message))
        if not cards:
            continue
        try:
            call("github", f"/repos/{full}/readme")
            readme = True
        except GatewayError as e:
            if "404" not in str(e):
                raise
            readme = False
        n = len(cards)
        count = f"{n}{'+' if n == 100 else ''} commit{'' if n == 1 else 's'}"
        out += cards
        out.append(card(f"gh-{name}", "github", "repo", cards[0]["date"],
                        f"Repo {name}: {count}, {'has a' if readme else 'no'} README", f"https://github.com/{full}",
                        repo=name, commits=n, first_commit=min(c["date"] for c in cards)[:10], has_readme=readme))
    return out
