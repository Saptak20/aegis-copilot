"""GitHub REST API client for AEGIS with caching and ETag support."""

import httpx
from typing import Any
from aegis.config import Settings
from aegis.services.cache import CacheManager, cache_github_issue, cache_github_comments


class GitHubError(Exception):
    """GitHub API error."""

    def __init__(self, message: str, status_code: int | None = None, response: httpx.Response | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.response = response


class GitHubClient:
    """GitHub REST API client with caching and ETag support."""

    BASE_URL = "https://api.github.com"

    def __init__(
        self,
        settings: Settings | None = None,
        token: str | None = None,
        cache: "CacheManager | None" = None,
    ) -> None:
        self._settings = settings
        self._token = token or (settings.github_token if settings else None)
        self._headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._token:
            self._headers["Authorization"] = f"Bearer {self._token}"

        # Cache manager (shared or new instance)
        self._cache = cache or CacheManager()
        self._client = httpx.Client(
            base_url=self.BASE_URL,
            headers=self._headers,
            timeout=30.0,
        )

    def _issue_cache_key(self, owner: str, repo: str, issue_number: int) -> str:
        """Generate stable cache key for a GitHub issue."""
        return f"github:issue:{owner}:{repo}:{issue_number}"

    def _comments_cache_key(self, owner: str, repo: str, issue_number: int) -> str:
        """Generate stable cache key for issue comments."""
        return f"github:comments:{owner}:{repo}:{issue_number}"

    def _fetch_with_conditional(
        self,
        url: str,
        etag: str | None = None,
    ) -> httpx.Response:
        """Make a conditional GET request with If-None-Match header."""
        headers = {}
        if etag:
            headers["If-None-Match"] = etag
        return self._client.get(url, headers=headers)

    def _parse_issue(self, issue: dict[str, Any], comments: list[dict[str, Any]]) -> dict[str, Any]:
        """Parse raw issue and comments into normalized format."""
        return {
            "title": issue.get("title"),
            "body": issue.get("body") or "",
            "state": issue.get("state"),
            "labels": [label.get("name") for label in issue.get("labels", [])],
            "author": issue.get("user", {}).get("login"),
            "created_at": issue.get("created_at"),
            "updated_at": issue.get("updated_at"),
            "number": issue.get("number"),
            "html_url": issue.get("html_url"),
            "comments": [
                {
                    "author": c.get("user", {}).get("login"),
                    "body": c.get("body"),
                    "created_at": c.get("created_at"),
                }
                for c in comments
            ],
        }

    def fetch_issue(self, owner: str, repo: str, issue_number: int) -> dict[str, Any]:
        """Fetch a single issue with comments, using cache and ETag conditional requests."""
        issue_key = self._issue_cache_key(owner, repo, issue_number)
        comments_key = self._comments_cache_key(owner, repo, issue_number)

        # Try to get cached issue with ETag
        cached_issue, issue_etag = self._cache.get_with_etag(self._issue_cache_key(owner, repo, issue_number))
        cached_comments, comments_etag = self._cache.get_with_etag(self._comments_cache_key(owner, repo, issue_number))

        # If we have a fully cached issue with comments, and it's fresh, return it
        if cached_issue and cached_comments:
            return self._parse_issue(cached_issue, cached_comments)

        # Make conditional request for issue
        issue_url = f"/repos/{owner}/{repo}/issues/{issue_number}"
        try:
            issue_resp = self._fetch_with_conditional(issue_url, issue_etag)
        except httpx.RequestError as e:
            # If we have a cached issue (even without comments), return it with stale data
            if cached_issue:
                comments = cached_comments or []
                return self._parse_issue(cached_issue, comments)
            raise GitHubError(f"Network error fetching issue: {e}", status_code=None, response=None)

        # Handle HTTP responses
        if issue_resp.status_code == 304:
            # Not modified - use cached issue
            if not cached_issue:
                # Inconsistent state: 304 but no cached data - treat as miss
                cached_issue = None
            else:
                # Refresh cache freshness
                self._cache.set(
                    self._issue_cache_key(owner, repo, issue_number),
                    cached_issue,
                    etag=issue_etag,
                )
        elif issue_resp.status_code == 200:
            cached_issue = issue_resp.json()
            new_etag = issue_resp.headers.get("ETag")
            self._cache.set(
                self._issue_cache_key(owner, repo, issue_number),
                cached_issue,
                etag=new_etag,
            )
        elif issue_resp.status_code == 404:
            raise GitHubError(
                f"Repository {owner}/{repo} or issue #{issue_number} not found",
                status_code=404,
                response=issue_resp,
            )
        elif issue_resp.status_code == 403:
            raise GitHubError(
                "GitHub API rate limit exceeded or access forbidden. Set GITHUB_TOKEN to increase limits.",
                status_code=403,
                response=issue_resp,
            )
        elif issue_resp.status_code == 429:
            raise GitHubError(
                "GitHub API rate limit exceeded. Please wait before retrying.",
                status_code=429,
                response=issue_resp,
            )
        elif issue_resp.status_code >= 500:
            # Server error - if we have cached data, return it; otherwise raise
            if cached_issue:
                comments = cached_comments or []
                return self._parse_issue(cached_issue, comments)
            raise GitHubError(
                f"GitHub server error: {issue_resp.status_code}",
                status_code=issue_resp.status_code,
                response=issue_resp,
            )
        else:
            issue_resp.raise_for_status()
            cached_issue = issue_resp.json()
            new_etag = issue_resp.headers.get("ETag")
            self._cache.set(
                self._issue_cache_key(owner, repo, issue_number),
                cached_issue,
                etag=new_etag,
            )

        # Fetch comments (with conditional request if we have cached comments)
        comments_url = f"/repos/{owner}/{repo}/issues/{issue_number}/comments"
        try:
            comments_resp = self._fetch_with_conditional(comments_url, comments_etag)
        except httpx.RequestError as e:
            # Network error - use cached comments if available, otherwise empty
            comments = cached_comments or []
            return self._parse_issue(cached_issue, comments)

        if comments_resp.status_code == 304:
            if not cached_comments:
                comments = []
            else:
                comments = cached_comments
                # Refresh cache freshness
                self._cache.set(
                    self._comments_cache_key(owner, repo, issue_number),
                    cached_comments,
                    etag=comments_etag,
                )
        elif comments_resp.status_code == 200:
            cached_comments = comments_resp.json()
            new_etag = comments_resp.headers.get("ETag")
            self._cache.set(
                self._comments_cache_key(owner, repo, issue_number),
                cached_comments,
                etag=new_etag,
            )
            comments = cached_comments
        elif comments_resp.status_code >= 500:
            comments = cached_comments or []
        else:
            comments_resp.raise_for_status()
            cached_comments = comments_resp.json()
            new_etag = comments_resp.headers.get("ETag")
            self._cache.set(
                self._comments_cache_key(owner, repo, issue_number),
                cached_comments,
                etag=new_etag,
            )
            comments = cached_comments

        return self._parse_issue(cached_issue, comments or [])


def get_github_client(settings: Settings | None = None, cache: "CacheManager | None" = None) -> GitHubClient:
    """Get a GitHub client instance."""
    return GitHubClient(settings, cache=cache)