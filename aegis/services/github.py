
"""GitHub REST API client for AEGIS with caching, ETag support, and pagination."""

import re
from typing import Any
from urllib.parse import urljoin

import httpx

from aegis.config import Settings
from aegis.services.cache import CacheManager


class GitHubError(Exception):
    """GitHub API error."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        response: httpx.Response | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.response = response


class GitHubClient:
    """GitHub REST API client with caching and pagination support."""

    BASE_URL = "https://api.github.com"

    def __init__(
        self,
        settings: Settings | None = None,
        token: str | None = None,
        cache: CacheManager | None = None,
    ) -> None:
        self._settings = settings
        self._token = token or (
            settings.github_token if settings else None
        )

        self._headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        if self._token:
            self._headers["Authorization"] = f"Bearer {self._token}"

        self._cache = cache or CacheManager()

        self._client = httpx.Client(
            base_url=self.BASE_URL,
            headers=self._headers,
            timeout=30.0,
        )

    def _issue_cache_key(
        self,
        owner: str,
        repo: str,
        issue_number: int,
    ) -> str:
        return f"github:issue:{owner}:{repo}:{issue_number}"

    def _comments_cache_key(
        self,
        owner: str,
        repo: str,
        issue_number: int,
    ) -> str:
        return f"github:comments:{owner}:{repo}:{issue_number}"

    def _fetch_with_conditional(
        self,
        url: str,
        etag: str | None = None,
        params: dict | None = None,
    ) -> httpx.Response:
        """Fetch a resource using conditional ETag requests."""

        headers = {}

        if etag:
            headers["If-None-Match"] = etag

        return self._client.get(
            url,
            headers=headers,
            params=params,
        )

    def _get_next_page(
        self,
        response: httpx.Response,
    ) -> str | None:
        """Extract the next page URL from GitHub's Link header."""

        link_header = response.headers.get("Link", "")

        for link in link_header.split(","):
            match = re.match(
                r'\s*<([^>]+)>\s*;\s*rel="?([^";]+)"?',
                link,
            )

            if match and match.group(2) == "next":
                return urljoin(self.BASE_URL, match.group(1))

        return None

    def _handle_comments_error(
        self,
        response: httpx.Response,
    ) -> None:
        """Convert GitHub HTTP errors into GitHubError."""

        status = response.status_code

        if status == 403:
            raise GitHubError(
                "GitHub API rate limit exceeded or access forbidden. "
                "Set GITHUB_TOKEN to increase limits.",
                status_code=403,
                response=response,
            )

        if status == 404:
            raise GitHubError(
                "GitHub issue comments were not found.",
                status_code=404,
                response=response,
            )

        if status == 429:
            raise GitHubError(
                "GitHub API rate limit exceeded. Please wait before retrying.",
                status_code=429,
                response=response,
            )

        if status >= 500:
            raise GitHubError(
                f"GitHub server error while fetching comments: {status}",
                status_code=status,
                response=response,
            )

        response.raise_for_status()

        raise GitHubError(
            f"Unexpected GitHub response while fetching comments: {status}",
            status_code=status,
            response=response,
        )

    def _fetch_all_comments(
        self,
        owner: str,
        repo: str,
        issue_number: int,
        cached_comments: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Fetch every comment page and cache the combined result.

        Comments use TTL-based caching rather than ETags because
        each paginated response can have a different ETag.
        """

        comments_key = self._comments_cache_key(
            owner,
            repo,
            issue_number,
        )

        if cached_comments is not None:
            return cached_comments

        url = (
            f"/repos/{owner}/{repo}/issues/"
            f"{issue_number}/comments"
        )

        params = {"per_page": 100}
        all_comments = []

        try:
            while url:
                response = self._client.get(
                    url,
                    params=params,
                )

                # The next-page URL already contains its pagination parameters.
                params = None

                if response.status_code != 200:
                    self._handle_comments_error(response)

                page_comments = response.json()

                if not isinstance(page_comments, list):
                    raise GitHubError(
                        "Unexpected response format from GitHub comments API."
                    )

                all_comments.extend(page_comments)

                url = self._get_next_page(response)

        except httpx.RequestError as exc:
            if cached_comments is not None:
                return cached_comments

            raise GitHubError(
                f"Network error fetching issue comments: {exc}",
                status_code=None,
                response=None,
            ) from exc

        except GitHubError as exc:
            if (
                cached_comments is not None
                and (
                    exc.status_code is None
                    or exc.status_code >= 500
                )
            ):
                return cached_comments

            raise

        # Cache the complete combined comments list.
        # No single-page ETag is attached to this aggregate.
        self._cache.set(
            comments_key,
            all_comments,
        )

        return all_comments

    def _parse_issue(
        self,
        issue: dict[str, Any],
        comments: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Normalize raw GitHub issue and comment data."""

        return {
            "title": issue.get("title"),
            "body": issue.get("body") or "",
            "state": issue.get("state"),
            "labels": [
                label.get("name")
                for label in issue.get("labels", [])
            ],
            "author": issue.get("user", {}).get("login"),
            "created_at": issue.get("created_at"),
            "updated_at": issue.get("updated_at"),
            "number": issue.get("number"),
            "html_url": issue.get("html_url"),
            "comments": [
                {
                    "author": comment.get("user", {}).get("login"),
                    "body": comment.get("body"),
                    "created_at": comment.get("created_at"),
                }
                for comment in comments
            ],
        }

    def fetch_issue(
        self,
        owner: str,
        repo: str,
        issue_number: int,
    ) -> dict[str, Any]:
        """Fetch a GitHub issue and all its comments."""

        issue_key = self._issue_cache_key(
            owner,
            repo,
            issue_number,
        )

        comments_key = self._comments_cache_key(
            owner,
            repo,
            issue_number,
        )

        cached_issue, issue_etag = self._cache.get_with_etag(
            issue_key
        )

        cached_comments, _ = self._cache.get_with_etag(
            comments_key
        )

        # Both cached resources are available.
        # An empty comments list is also a valid cache hit.
        if (
            cached_issue is not None
            and cached_comments is not None
        ):
            return self._parse_issue(
                cached_issue,
                cached_comments,
            )

        issue_url = (
            f"/repos/{owner}/{repo}/issues/{issue_number}"
        )

        try:
            issue_response = self._fetch_with_conditional(
                issue_url,
                issue_etag,
            )

        except httpx.RequestError as exc:
            if cached_issue is not None:
                return self._parse_issue(
                    cached_issue,
                    cached_comments or [],
                )

            raise GitHubError(
                f"Network error fetching issue: {exc}",
                status_code=None,
                response=None,
            ) from exc

        status = issue_response.status_code

        if status == 304:
            if cached_issue is None:
                raise GitHubError(
                    "GitHub returned 304 but no cached issue exists.",
                    status_code=304,
                    response=issue_response,
                )

            # Refresh the cached issue's TTL.
            self._cache.set(
                issue_key,
                cached_issue,
                etag=issue_etag,
            )

        elif status == 200:
            cached_issue = issue_response.json()

            self._cache.set(
                issue_key,
                cached_issue,
                etag=issue_response.headers.get("ETag"),
            )

        elif status == 404:
            raise GitHubError(
                f"Repository {owner}/{repo} or issue "
                f"#{issue_number} not found",
                status_code=404,
                response=issue_response,
            )

        elif status == 403:
            raise GitHubError(
                "GitHub API rate limit exceeded or access forbidden. "
                "Set GITHUB_TOKEN to increase limits.",
                status_code=403,
                response=issue_response,
            )

        elif status == 429:
            raise GitHubError(
                "GitHub API rate limit exceeded. Please wait before retrying.",
                status_code=429,
                response=issue_response,
            )

        elif status >= 500:
            if cached_issue is not None:
                return self._parse_issue(
                    cached_issue,
                    cached_comments or [],
                )

            raise GitHubError(
                f"GitHub server error: {status}",
                status_code=status,
                response=issue_response,
            )

        else:
            issue_response.raise_for_status()

            cached_issue = issue_response.json()

            self._cache.set(
                issue_key,
                cached_issue,
                etag=issue_response.headers.get("ETag"),
            )

        # Fetch all comment pages.
        comments = self._fetch_all_comments(
            owner,
            repo,
            issue_number,
            cached_comments,
        )

        return self._parse_issue(
            cached_issue,
            comments,
        )


def get_github_client(
    settings: Settings | None = None,
    cache: CacheManager | None = None,
) -> GitHubClient:
    """Create a GitHub client instance."""

    return GitHubClient(
        settings,
        cache=cache,
    )
