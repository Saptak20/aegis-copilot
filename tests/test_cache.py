"""Tests for AEGIS cache manager."""

import unittest
import tempfile
import os
import time

from aegis.services.cache import CacheManager, cache_github_issue, cache_github_comments


class TestCacheManager(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_cache.db")
        self.cache = CacheManager(db_path=self.db_path, default_ttl=3600)

    def tearDown(self):
        # Clean up temp files
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
        os.rmdir(self.temp_dir)

    def test_cache_set_and_get(self):
        self.cache.set("test_key", {"data": "test_value"})
        result = self.cache.get("test_key")
        self.assertIsNotNone(result)
        self.assertEqual(result["data"], "test_value")

    def test_cache_miss(self):
        result = self.cache.get("nonexistent_key")
        self.assertIsNone(result)

    def test_cache_ttl_expiration(self):
        # Set with very short TTL (1 second)
        self.cache.set("short_lived", "value", ttl=1)
        result = self.cache.get("short_lived")
        self.assertIsNotNone(result)

        # Wait for expiration
        time.sleep(1.5)
        result = self.cache.get("short_lived")
        self.assertIsNone(result)

    def test_cache_no_ttl_when_zero(self):
        # TTL of 0 means no expiration
        self.cache.set("permanent", "value", ttl=0)
        result = self.cache.get("permanent")
        self.assertIsNotNone(result)
        self.assertEqual(result, "value")

    def test_cache_update(self):
        self.cache.set("update_key", "original_value")
        self.assertEqual(self.cache.get("update_key"), "original_value")

        self.cache.set("update_key", "updated_value")
        self.assertEqual(self.cache.get("update_key"), "updated_value")

    def test_cache_delete(self):
        self.cache.set("to_delete", "value")
        self.assertIsNotNone(self.cache.get("to_delete"))

        deleted = self.cache.delete("to_delete")
        self.assertTrue(deleted)
        self.assertIsNone(self.cache.get("to_delete"))

        # Deleting non-existent key returns False
        deleted = self.cache.delete("nonexistent")
        self.assertFalse(deleted)

    def test_cache_etag_storage_and_retrieval(self):
        self.cache.set("etag_key", "value", etag="abc123")
        value, etag = self.cache.get_with_etag("etag_key")
        self.assertEqual(value, "value")
        self.assertEqual(etag, "abc123")

    def test_cache_etag_update(self):
        self.cache.set("etag_key", "value1", etag="etag1")
        self.cache.set("etag_key", "value2", etag="etag2")
        value, etag = self.cache.get_with_etag("etag_key")
        self.assertEqual(value, "value2")
        self.assertEqual(etag, "etag2")

    def test_cache_clear_expired(self):
        self.cache.set("expired1", "value1", ttl=1)
        self.cache.set("expired2", "value2", ttl=1)
        self.cache.set("active", "value3", ttl=3600)

        time.sleep(1.5)
        deleted = self.cache.clear_expired()
        self.assertEqual(deleted, 2)

        self.assertIsNone(self.cache.get("expired1"))
        self.assertIsNone(self.cache.get("expired2"))
        self.assertIsNotNone(self.cache.get("active"))

    def test_cache_clear_all(self):
        self.cache.set("key1", "value1")
        self.cache.set("key2", "value2")
        self.cache.set("key3", "value3")

        deleted = self.cache.clear_all()
        self.assertEqual(deleted, 3)
        self.assertIsNone(self.cache.get("key1"))
        self.assertIsNone(self.cache.get("key2"))
        self.assertIsNone(self.cache.get("key3"))

    def test_cache_stats(self):
        self.cache.set("key1", "value1")
        self.cache.set("key2", "value2", ttl=1)
        time.sleep(1.5)

        stats = self.cache.get_stats()
        self.assertEqual(stats["total_entries"], 2)
        self.assertEqual(stats["expired_entries"], 1)
        self.assertEqual(stats["active_entries"], 1)
        self.assertGreater(stats["total_size_bytes"], 0)

    def test_complex_values(self):
        complex_data = {
            "list": [1, 2, 3],
            "nested": {"a": 1, "b": "test"},
            "null_value": None,
            "bool": True,
        }
        self.cache.set("complex", complex_data)
        result = self.cache.get("complex")
        self.assertEqual(result, complex_data)

    def test_cache_key_generation_helpers(self):
        key = cache_github_issue("microsoft", "vscode", 12345)
        self.assertEqual(key, "github:issue:microsoft:vscode:12345")

        key = cache_github_comments("microsoft", "vscode", 12345)
        self.assertEqual(key, "github:comments:microsoft:vscode:12345")


class TestCachePersistence(unittest.TestCase):
    """Test that cache persists across manager instances."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_cache.db")

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
        os.rmdir(self.temp_dir)

    def test_cache_persists_across_instances(self):
        # Create first cache instance and store data
        cache1 = CacheManager(db_path=self.db_path, default_ttl=3600)
        cache1.set("persistent_key", "persistent_value")

        # Create new instance with same DB
        cache2 = CacheManager(db_path=self.db_path, default_ttl=3600)
        result = cache2.get("persistent_key")

        self.assertEqual(result, "persistent_value")

    def test_ttl_respected_across_instances(self):
        cache1 = CacheManager(db_path=self.db_path, default_ttl=1)
        cache1.set("short_lived", "value")

        # Wait for expiration
        time.sleep(1.5)

        cache2 = CacheManager(db_path=self.db_path, default_ttl=3600)
        result = cache2.get("short_lived")
        self.assertIsNone(result)


class TestCacheConcurrency(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_cache.db")
        self.cache = CacheManager(db_path=self.db_path, default_ttl=3600)

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
        os.rmdir(self.temp_dir)

    def test_overwrite_same_key(self):
        self.cache.set("key", "value1")
        self.cache.set("key", "value2")
        self.cache.set("key", "value3")
        result = self.cache.get("key")
        self.assertEqual(result, "value3")


if __name__ == "__main__":
    unittest.main()