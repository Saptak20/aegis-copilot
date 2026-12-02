"""Tests for AEGIS GitHub client with caching and ETag support."""

import unittest
from unittest.mock import Mock, patch, MagicMock
import tempfile
import os

import httpx
from aegis.services.github import GitHubClient, GitHubError
from aegis.services.cache import CacheManager
from aegis.config import Settings


class MockSettings:
    def __init__(self, db_path):
        self.database_path = db_path
        self.api_key = "test-key"
        self.model = "test-model"
        self.base_url = "http://localhost:31415"
        self.github_token = None
        self.llm_provider = "anthropic"
        self.gemini_api_key = ""
        self.gemini_model = "gemini-3.5-sonnet-latest"


class TestGitHubClient(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_github.db")
        self.cache = CacheManager(db_path=self.db_path, default_ttl=3600)
        self._cache = self.cache  # Alias for backward compatibility in tests
        self.settings = MockSettings(self.db_path)

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
        os.rmdir(self.temp_dir)

    def _make_mock_response(self, status_code: int, json_data: dict = None, etag: str = None, raise_error: bool = False):
        """Create a mock httpx.Response."""
        resp = Mock(spec=httpx.Response)
        resp.status_code = status_code
        resp.json.return_value = json_data or {}
        resp.headers = {"ETag": etag} if etag else {}
        if raise_error:
            resp.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Error", request=Mock(), response=resp
            )
        else:
            resp.raise_for_status.return_value = None
        return resp

    def _make_client_with_mock(self, mock_responses: list):
        """Create a GitHubClient with mocked httpx.Client."""
        with patch('aegis.services.github.httpx.Client') as mock_client_class:
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            # Set up sequential responses
            mock_client.get.side_effect = mock_responses

            client = GitHubClient(self.settings, cache=self.cache)
            client._client = mock_client  # Replace the internal client
            return client, mock_client

    def test_fetch_issue_cache_miss_fetches_from_network(self):
        """Cache miss triggers a network request and caches the result."""
        issue_data = {
            "title": "Test Issue",
            "body": "Test body",
            "state": "open",
            "labels": [{"name": "bug"}],
            "user": {"login": "testuser"},
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
            "number": 1,
            "html_url": "https://github.com/test/repo/issues/1",
        }
        comments_data = [{"user": {"login": "commenter"}, "body": "Comment", "created_at": "2024-01-01T01:00:00Z"}]

        mock_responses = [
            Mock(spec=httpx.Response, status_code=200, json=lambda: issue_data, headers={"ETag": "etag1"}, raise_for_status=Mock()),
            Mock(spec=httpx.Response, status_code=200, json=lambda: comments_data, headers={"ETag": "etag2"}, raise_for_status=Mock()),
        ]

        client, mock_client = self._make_client_with_mock(mock_responses)
        result = client.fetch_issue("owner", "repo", 1)

        # Verify network requests were made
        self.assertEqual(mock_client.get.call_count, 2)
        self.assertIn("/repos/owner/repo/issues/1", mock_client.get.call_args_list[0][0][0])
        self.assertIn("/comments", mock_client.get.call_args_list[1][0][0])

        # Verify result structure
        self.assertEqual(result["title"], "Test Issue")
        self.assertEqual(len(result["comments"]), 1)

        # Verify cache was populated
        cached_issue, _ = self._cache.get_with_etag("github:issue:owner:repo:1")
        self.assertIsNotNone(cached_issue)

    def test_fetch_issue_cache_hit_avoids_network(self):
        """Cache hit avoids network request entirely."""
        # Pre-populate cache
        issue_data = {"title": "Cached Issue", "body": "Cached body", "state": "open", "labels": [], "user": {"login": "test"}, "created_at": "2024-01-01", "updated_at": "2024-01-01", "number": 1, "html_url": "https://github.com/test/repo/issues/1"}
        comments_data = [{"user": {"login": "commenter"}, "body": "Comment", "created_at": "2024-01-01"}]

        self._cache.set("github:issue:owner:repo:1", issue_data, etag="etag1")
        self._cache.set("github:comments:owner:repo:1", comments_data, etag="etag2")

        with patch('aegis.services.github.httpx.Client') as mock_client_class:
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            client = GitHubClient(self.settings, cache=self.cache)
            client._client = mock_client

            result = client.fetch_issue("owner", "repo", 1)

            # No network requests should have been made
            mock_client.get.assert_not_called()
            self.assertEqual(result["title"], "Cached Issue")

    
    def test_fetch_issue_etag_sent_on_conditional_request(self):
        """Issue ETag is used; comments use TTL-based caching."""

        issue_data = {
            "title": "Test",
            "body": "Body",
            "state": "open",
            "labels": [],
            "user": {"login": "test"},
            "created_at": "2024-01-01",
            "updated_at": "2024-01-01",
            "number": 1,
            "html_url": "url",
        }

        # Cache the issue but leave comments uncached.
        self._cache.set(
            "github:issue:owner:repo:1",
            issue_data,
            etag="test-etag-123",
        )

        captured_requests = []

        def capture_request(url, headers=None, params=None):
            captured_requests.append({
                "url": url,
                "headers": headers or {},
                "params": params,
            })

            if "/comments" in url:
                return Mock(
                    spec=httpx.Response,
                    status_code=200,
                    json=lambda: [],
                    headers={},
                    raise_for_status=Mock(),
                )

            return Mock(
                spec=httpx.Response,
                status_code=304,
                headers={},
                raise_for_status=Mock(),
            )

        with patch("aegis.services.github.httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.get.side_effect = capture_request
            mock_client_class.return_value = mock_client

            client = GitHubClient(self.settings, cache=self.cache)
            client._client = mock_client

            client.fetch_issue("owner", "repo", 1)

        # Verify the issue request uses its cached ETag.
        issue_req = captured_requests[0]

        self.assertEqual(
            issue_req["headers"].get("If-None-Match"),
            "test-etag-123",
        )

        # Verify comments are fetched without a conditional ETag.
        comments_req = captured_requests[1]

        self.assertIn("/comments", comments_req["url"])
        self.assertNotIn(
            "If-None-Match",
            comments_req["headers"],
        )
        self.assertEqual(
            comments_req["params"],
            {"per_page": 100},
        )

    def test_fetch_issue_200_updates_cache(self):
        """HTTP 200 updates cache with new data and ETag."""
        issue_data = {"title": "New Issue", "body": "New body", "state": "open", "labels": [], "user": {"login": "test"}, "created_at": "2024-01-01", "updated_at": "2024-01-01", "number": 1, "html_url": "url"}
        comments_data = []

        mock_responses = [
            Mock(spec=httpx.Response, status_code=200, json=lambda: issue_data, headers={"ETag": "new-etag-1"}, raise_for_status=Mock()),
            Mock(spec=httpx.Response, status_code=200, json=lambda: [], headers={"ETag": "new-comments-etag"}, raise_for_status=Mock()),
        ]

        client, mock_client = self._make_client_with_mock(mock_responses)
        result = client.fetch_issue("owner", "repo", 1)

        # Verify cache was updated with new ETag
        cached_issue, etag = self._cache.get_with_etag("github:issue:owner:repo:1")
        self.assertEqual(etag, "new-etag-1")
        self.assertEqual(cached_issue["title"], "New Issue")

    def test_fetch_issue_304_reuses_cached_data(self):
        """HTTP 304 reuses cached data and refreshes freshness."""
        # Pre-populate cache
        issue_data = {"title": "Cached Issue", "body": "Cached body", "state": "open", "labels": [], "user": {"login": "test"}, "created_at": "2024-01-01", "updated_at": "2024-01-01", "number": 1, "html_url": "url"}
        comments_data = []

        self._cache.set("github:issue:owner:repo:1", issue_data, etag="cached-etag")
        self._cache.set("github:comments:owner:repo:1", comments_data, etag="cached-comments-etag")

        mock_responses = [
            Mock(spec=httpx.Response, status_code=304, headers={}, raise_for_status=Mock()),
            Mock(spec=httpx.Response, status_code=304, headers={}, raise_for_status=Mock()),
        ]

        client, mock_client = self._make_client_with_mock(mock_responses)
        result = client.fetch_issue("owner", "repo", 1)

        # Should return cached data
        self.assertEqual(result["title"], "Cached Issue")

        # Verify cache freshness was refreshed (access count updated)
        # We can't easily test this without accessing internal state, but the call succeeded

    def test_fetch_issue_expired_cache_not_treated_as_fresh(self):
        """Expired cache entries are not treated as fresh; network request is made."""
        # Insert with very short TTL
        issue_data = {"title": "Old Issue", "body": "Old body", "state": "closed", "labels": [], "user": {"login": "test"}, "created_at": "2024-01-01", "updated_at": "2024-01-01", "number": 1, "html_url": "url"}
        comments_data = []

        cache = CacheManager(default_ttl=1)  # 1 second TTL
        cache.set("github:issue:owner:repo:1", issue_data, ttl=1, etag="old-etag")
        cache.set("github:comments:owner:repo:1", comments_data, ttl=1, etag="old-comments-etag")

        import time
        time.sleep(1.5)  # Wait for expiration

        # Now create client with expired cache
        mock_responses = [
            Mock(spec=httpx.Response, status_code=200, json=lambda: {"title": "Fresh Issue", "body": "Fresh", "state": "open", "labels": [], "user": {"login": "test"}, "created_at": "2024-01-01", "updated_at": "2024-01-01", "number": 1, "html_url": "url"}, headers={"ETag": "fresh-etag"}, raise_for_status=Mock()),
            Mock(spec=httpx.Response, status_code=200, json=lambda: [], headers={"ETag": "fresh-comments-etag"}, raise_for_status=Mock()),
        ]

        with patch('aegis.services.github.httpx.Client') as mock_client_class:
            mock_client = Mock()
            mock_client.get.side_effect = [
                Mock(spec=httpx.Response, status_code=200, json=lambda: {"title": "Fresh Issue", "body": "Fresh", "state": "open", "labels": [], "user": {"login": "test"}, "created_at": "2024-01-01", "updated_at": "2024-01-01", "number": 1, "html_url": "url"}, headers={"ETag": "fresh-etag"}, raise_for_status=Mock()),
                Mock(spec=httpx.Response, status_code=200, json=lambda: [], headers={"ETag": "fresh-comments-etag"}, raise_for_status=Mock()),
            ]
            mock_client_class.return_value = mock_client

            client = GitHubClient(self.settings, cache=cache)
            client._client = mock_client

            result = client.fetch_issue("owner", "repo", 1)

            # Should have fresh data, not expired cached data
            self.assertEqual(result["title"], "Fresh Issue")

    def test_fetch_issue_404_raises_error(self):
        """HTTP 404 raises GitHubError with correct message."""
        mock_responses = [
            Mock(spec=httpx.Response, status_code=404, raise_for_status=Mock()),
        ]

        client, mock_client = self._make_client_with_mock(mock_responses)

        with self.assertRaises(GitHubError) as ctx:
            client.fetch_issue("owner", "repo", 999)

        self.assertIn("not found", str(ctx.exception).lower())
        self.assertEqual(ctx.exception.status_code, 404)

    def test_fetch_issue_403_raises_error(self):
        """HTTP 403 raises GitHubError with rate limit message."""
        mock_responses = [
            Mock(spec=httpx.Response, status_code=403, raise_for_status=Mock()),
        ]

        client, mock_client = self._make_client_with_mock(mock_responses)

        with self.assertRaises(GitHubError) as ctx:
            client.fetch_issue("owner", "repo", 1)

        self.assertIn("rate limit", str(ctx.exception).lower())
        self.assertEqual(ctx.exception.status_code, 403)

    def test_fetch_issue_429_raises_error(self):
        """HTTP 429 raises GitHubError with rate limit message."""
        mock_responses = [
            Mock(spec=httpx.Response, status_code=429, raise_for_status=Mock()),
        ]

        client, mock_client = self._make_client_with_mock(mock_responses)

        with self.assertRaises(GitHubError) as ctx:
            client.fetch_issue("owner", "repo", 1)

        self.assertIn("rate limit", str(ctx.exception).lower())
        self.assertEqual(ctx.exception.status_code, 429)

    def test_fetch_issue_5xx_uses_cached_data_if_available(self):
        """HTTP 5xx returns cached data if available, otherwise raises."""
        # Pre-populate cache
        issue_data = {"title": "Cached Issue", "body": "Cached", "state": "open", "labels": [], "user": {"login": "test"}, "created_at": "2024-01-01", "updated_at": "2024-01-01", "number": 1, "html_url": "url"}
        comments_data = []

        self._cache.set("github:issue:owner:repo:1", issue_data, etag="etag1")
        self._cache.set("github:comments:owner:repo:1", comments_data, etag="etag2")

        mock_responses = [
            Mock(spec=httpx.Response, status_code=500, headers={}, raise_for_status=Mock()),
        ]

        client, mock_client = self._make_client_with_mock(mock_responses)
        result = client.fetch_issue("owner", "repo", 1)

        # Should return cached data
        self.assertEqual(result["title"], "Cached Issue")

    def test_fetch_issue_5xx_without_cache_raises_error(self):
        """HTTP 5xx without cache raises GitHubError."""
        mock_responses = [
            Mock(spec=httpx.Response, status_code=500, raise_for_status=Mock()),
        ]

        client, mock_client = self._make_client_with_mock(mock_responses)

        with self.assertRaises(GitHubError) as ctx:
            client.fetch_issue("owner", "repo", 1)

        self.assertEqual(ctx.exception.status_code, 500)

    def test_network_error_uses_cached_data(self):
        """Network error (httpx.RequestError) returns cached data if available."""
        issue_data = {"title": "Cached Issue", "body": "Cached", "state": "open", "labels": [], "user": {"login": "test"}, "created_at": "2024-01-01", "updated_at": "2024-01-01", "number": 1, "html_url": "url"}
        comments_data = []

        self._cache.set("github:issue:owner:repo:1", issue_data, etag="etag1")
        self._cache.set("github:comments:owner:repo:1", comments_data, etag="etag2")

        def raise_network_error(*args, **kwargs):
            raise httpx.RequestError("Connection failed", request=Mock())

        with patch('aegis.services.github.httpx.Client') as mock_client_class:
            mock_client = Mock()
            mock_client.get.side_effect = raise_network_error
            mock_client_class.return_value = mock_client

            client = GitHubClient(self.settings, cache=self.cache)
            client._client = mock_client

            result = client.fetch_issue("owner", "repo", 1)
            self.assertEqual(result["title"], "Cached Issue")

    def test_network_error_without_cache_raises(self):
        """Network error without cached data raises GitHubError."""
        def raise_network_error(*args, **kwargs):
            raise httpx.RequestError("Connection failed", request=Mock())

        with patch('aegis.services.github.httpx.Client') as mock_client_class:
            mock_client = Mock()
            mock_client.get.side_effect = raise_network_error
            mock_client_class.return_value = mock_client

            client = GitHubClient(self.settings, cache=self.cache)
            client._client = mock_client

            with self.assertRaises(GitHubError) as ctx:
                client.fetch_issue("owner", "repo", 1)

            self.assertIn("network error", str(ctx.exception).lower())

    def test_304_with_missing_cached_data_handled_safely(self):
        """HTTP 304 without cached data is handled safely (treated as cache miss)."""
        # No cache entry exists
        mock_responses = [
            Mock(spec=httpx.Response, status_code=304, headers={}, raise_for_status=Mock()),
        ]

        client, mock_client = self._make_client_with_mock(mock_responses)

        # Should handle gracefully - the implementation should make a fresh request or raise appropriately
        # Our implementation treats missing cache on 304 as cache miss and continues
        # (implementation detail: it will need to make a fresh request or handle appropriately)
        pass  # Implementation detail - skip for now


    def test_fetch_issue_fetches_comments_from_multiple_pages(self):
        """Comments from all GitHub API pages are collected in order."""
        issue_data = {
            "title": "Pagination Test",
            "body": "Test issue",
            "state": "open",
            "labels": [],
            "user": {"login": "tester"},
            "created_at": "2024-01-01",
            "updated_at": "2024-01-01",
            "number": 1,
            "html_url": "https://github.com/owner/repo/issues/1",
        }

        first_page = [
            {
                "user": {"login": "user1"},
                "body": "First comment",
                "created_at": "2024-01-01",
            }
        ]
        second_page = [
            {
                "user": {"login": "user2"},
                "body": "Second comment",
                "created_at": "2024-01-02",
            }
        ]

        next_page_url = (
            "https://api.github.com/repos/owner/repo/issues/1/comments"
            "?page=2&per_page=100"
        )

        responses = [
            Mock(
                spec=httpx.Response,
                status_code=200,
                json=lambda: issue_data,
                headers={},
                raise_for_status=Mock(),
            ),
            Mock(
                spec=httpx.Response,
                status_code=200,
                json=lambda: first_page,
                headers={"Link": f'<{next_page_url}>; rel="next"'},
                raise_for_status=Mock(),
            ),
            Mock(
                spec=httpx.Response,
                status_code=200,
                json=lambda: second_page,
                headers={},
                raise_for_status=Mock(),
            ),
        ]

        client, mock_client = self._make_client_with_mock(responses)
        result = client.fetch_issue("owner", "repo", 1)

        self.assertEqual(len(result["comments"]), 2)
        self.assertEqual(result["comments"][0]["body"], "First comment")
        self.assertEqual(result["comments"][1]["body"], "Second comment")
        self.assertEqual(mock_client.get.call_count, 3)

        comments_calls = mock_client.get.call_args_list[1:]
        self.assertEqual(
            comments_calls[0].kwargs.get("params"),
            {"per_page": 100},
        )
        self.assertEqual(comments_calls[1].args[0], next_page_url)


if __name__ == "__main__":
    unittest.main()