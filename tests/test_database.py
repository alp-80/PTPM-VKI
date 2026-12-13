import tempfile
import unittest
from pathlib import Path

from src.database import (
    MAX_MESSAGE_LENGTH, MAX_NAME_LENGTH,
    DatabaseRepository, DuplicateIdError,
)


class Base(unittest.TestCase):
    def setUp(self):
        self.repo = DatabaseRepository(":memory:")

    def tearDown(self):
        self.repo.close()

    def _seed(self):
        self.repo.add(1, "alice", "Первый")
        self.repo.add(2, "bob", "<p>Второй <b>пост</b></p>")
        self.repo.add(3, "alice", "Третий")


class AddTest(Base):
    def test_ok(self):
        self.assertTrue(self.repo.add(10, "alice", "Привет"))
        self.assertEqual(self.repo.get_by_id(10),
                         {"id": 10, "name": "alice", "message": "Привет"})

    def test_duplicate(self):
        self.repo.add(10, "alice", "Привет")
        with self.assertRaises(DuplicateIdError):
            self.repo.add(10, "bob", "x")
        self.assertEqual(self.repo.get_by_id(10)["name"], "alice")

    def test_wrong_types(self):
        for args in [("10", "a", "t"), (10, 42, "t"), (10, "a", None)]:
            with self.assertRaises(TypeError):
                self.repo.add(*args)

    def test_too_long(self):
        with self.assertRaises(ValueError):
            self.repo.add(1, "u" * (MAX_NAME_LENGTH + 1), "t")
        with self.assertRaises(ValueError):
            self.repo.add(1, "a", "m" * (MAX_MESSAGE_LENGTH + 1))

    def test_max_lengths_ok(self):
        self.assertTrue(self.repo.add(1, "u" * MAX_NAME_LENGTH, "m" * MAX_MESSAGE_LENGTH))


class GetByIdTest(Base):
    def setUp(self):
        super().setUp(); self._seed()

    def test_ok(self):
        self.assertEqual(self.repo.get_by_id(2)["name"], "bob")

    def test_missing(self):
        self.assertIsNone(self.repo.get_by_id(999))

    def test_wrong_type(self):
        with self.assertRaises(TypeError):
            self.repo.get_by_id("1")


class GetByNameTest(Base):
    def setUp(self):
        super().setUp(); self._seed()

    def test_ok(self):
        self.assertEqual([r["id"] for r in self.repo.get_by_name("alice")], [1, 3])

    def test_empty(self):
        self.assertEqual(self.repo.get_by_name("nobody"), [])

    def test_case_sensitive(self):
        self.assertEqual(self.repo.get_by_name("Alice"), [])


class UpdateTest(Base):
    def setUp(self):
        super().setUp(); self._seed()

    def test_ok(self):
        self.assertTrue(self.repo.update(1, "Новый"))
        self.assertEqual(self.repo.get_by_id(1)["message"], "Новый")
        self.assertEqual(self.repo.get_by_id(2)["name"], "bob")

    def test_missing(self):
        self.assertFalse(self.repo.update(999, "x"))

    def test_too_long(self):
        with self.assertRaises(ValueError):
            self.repo.update(1, "m" * (MAX_MESSAGE_LENGTH + 1))
        self.assertEqual(self.repo.get_by_id(1)["message"], "Первый")

    def test_wrong_id_type(self):
        with self.assertRaises(TypeError):
            self.repo.update("1", "x")


class DeleteTest(Base):
    def setUp(self):
        super().setUp(); self._seed()

    def test_ok(self):
        self.assertTrue(self.repo.delete(2))
        self.assertIsNone(self.repo.get_by_id(2))
        self.assertEqual(len(self.repo.get_all()), 2)

    def test_missing(self):
        self.assertFalse(self.repo.delete(999))

    def test_twice(self):
        self.assertTrue(self.repo.delete(1))
        self.assertFalse(self.repo.delete(1))

    def test_keeps_others(self):
        self.repo.delete(1)
        self.assertEqual([r["id"] for r in self.repo.get_all()], [2, 3])


class FileStorageTest(unittest.TestCase):
    def test_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "nested" / "c.db"
            r = DatabaseRepository(db); r.add(1, "a", "m"); r.close()
            r = DatabaseRepository(db)
            try:
                self.assertEqual(r.get_by_id(1)["message"], "m")
            finally:
                r.close()


if __name__ == "__main__":
    unittest.main()