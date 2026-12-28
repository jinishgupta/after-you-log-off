"""GitHub guest. Reads commits from the listed repos, or from a visitor's public ones, and nothing else."""
import re
from concurrent.futures import ThreadPoolExecutor

from common import card, local
from gateway import GatewayError, call, call_json


LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")
OFFSET = re.compile(r"[+-](?:0\d|1[0-4]):[0-5]\d")
# Commit messages sometimes hold addresses, links or keys. Those are never repeated.
RISKY = re.compile(r"@|://|\b[\w+/=-]{24,}")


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
            if me.get("careful") and RISKY.search(message):
                message = ""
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


def public_facts(login, offset, most=8):
    """Fact cards for anyone's newest public repos. The connector belongs to this party's owner, so
    everything that is not plainly public is dropped, even if the connector could read it."""
    if not LOGIN.fullmatch(login) or not OFFSET.fullmatch(offset):
        raise ValueError("bad username or time zone")
    try:
        person = call_json("github", f"/users/{login}")
        repos = call_json("github", f"/users/{login}/repos?type=owner&sort=pushed&per_page=30")
    except GatewayError as e:
        if "404" in str(e):
            raise LookupError(login) from None
        raise
    names = [r["full_name"] for r in repos
             if r.get("private") is False and r.get("visibility", "public") == "public" and not r.get("fork")
             and r["owner"]["login"].lower() == login.lower()][:most]
    me = {"utc_offset": offset, "github_author": login, "github_names": [login, person.get("name") or login], "careful": True}

    def one(full):
        try:
            return facts({**me, "github_repos": [full]})
        except GatewayError:
            return []  # an empty repo answers with an error
    with ThreadPoolExecutor(8) as pool:
        return [c for cards in pool.map(one, names) for c in cards]
