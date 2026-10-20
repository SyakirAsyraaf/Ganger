import requests
import re
import os


class GitHubFetcher:
    def __init__(self, token=None):
        self.token = token or os.environ.get("GITHUB_TOKEN", "")
        self.session = requests.Session()
        if self.token:
            self.session.headers["Authorization"] = f"token {self.token}"
        self.session.headers["Accept"] = "application/vnd.github.v3+json"

    def fetch_repo(self, repo_url: str) -> dict:
        parsed = self._parse_repo_url(repo_url)
        owner, repo, branch = parsed["owner"], parsed["repo"], parsed.get("branch")

        if not branch:
            branch = self._get_default_branch(owner, repo)

        tree = self._get_file_tree(owner, repo, branch)

        allowed_exts = {
            ".xml", ".kt", ".java", ".gradle", ".properties",
            ".kts", ".swift", ".storyboard", ".xib",
        }
        skip_dirs = {
            "build", ".gradle", ".git", "node_modules",
            "test", "androidTest", "mocks", "fixtures",
        }

        files = []
        total_loc = 0
        for item in tree:
            path = item["path"]
            if item["type"] != "blob":
                continue
            if any(skip in path.lower() for skip in skip_dirs):
                continue
            ext = os.path.splitext(path)[1].lower()
            if ext not in allowed_exts:
                continue
            if item.get("size", 0) > 500_000:
                continue

            content = self._fetch_file_content(owner, repo, branch, path)
            loc = content.count("\n") + 1 if content else 0
            total_loc += loc

            files.append({
                "filename": path,
                "path": path,
                "type": ext.lstrip("."),
                "content": content,
                "loc": loc
            })

        repo_full_name = f"{owner}/{repo}"
        return {
            "repo": repo_full_name,
            "repo_name": repo_full_name,
            "branch": branch,
            "default_branch": branch,
            "total_files": len(files),
            "total_loc": total_loc,
            "files": files,
        }

    def _parse_repo_url(self, url: str):
        url = url.strip().rstrip("/")
        m = re.match(
            r"(?:https?://)?(?:www\.)?github\.com/([^/]+)/([^/]+)(?:/(?:tree|blob)/([^/]+))?",
            url,
        )
        if m:
            owner, repo, branch = m.group(1), m.group(2), m.group(3)
        else:
            parts = url.split("/")
            if len(parts) >= 2:
                owner, repo = parts[-2], parts[-1]
            else:
                raise ValueError(f"Cannot parse repository URL: {url}")
            branch = None

        repo = repo.replace(".git", "")
        return {"owner": owner, "repo": repo, "branch": branch}

    def _get_default_branch(self, owner: str, repo: str) -> str:
        try:
            resp = self.session.get(f"https://api.github.com/repos/{owner}/{repo}", timeout=15)
            resp.raise_for_status()
            return resp.json().get("default_branch", "main")
        except Exception:
            return "main"

    def _get_file_tree(self, owner: str, repo: str, branch: str):
        url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
        resp = self.session.get(url, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        return data.get("tree", [])

    def _fetch_file_content(self, owner: str, repo: str, branch: str, path: str) -> str:
        raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
        try:
            resp = self.session.get(raw_url, timeout=15)
            resp.raise_for_status()
            return resp.text
        except Exception:
            return ""