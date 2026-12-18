import unittest

try:
    import sqlalchemy  # noqa: F401
    HAVE_SQLALCHEMY = True
except Exception:  # pragma: no cover
    HAVE_SQLALCHEMY = False


@unittest.skipUnless(HAVE_SQLALCHEMY, "SQLAlchemy is not installed in this environment")
class DatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app import config, database
        from app.services import repository, storage

        cls.config, cls.database, cls.repository, cls.storage = config, database, repository, storage
        database.init_db()

    def _make(self, db, name="a.jpg", **kw):
        inv_id, stored = self.storage.save_upload(b"\xff\xd8\xff" + b"0" * 64, ".jpg")
        return self.repository.create_investigation(
            db, inv_id=inv_id, original_filename=name, stored_filename=stored, file_path=f"uploads/{stored}",
            file_size=67, image_format="JPEG", width=100, height=80, metadata={"format": "JPEG"}, **kw)

    def test_tables_are_created_automatically(self):
        from sqlalchemy import inspect
        self.assertIn("investigations", inspect(self.database.engine).get_table_names())
        self.assertEqual(self.database.check_database()["status"], "ok")

    def test_records_persist_across_sessions_and_engine_restart(self):
        db = self.database.SessionLocal()
        inv = self._make(db, "persist.jpg")
        inv.status, inv.assessment, inv.suspicion_score = "completed", "suspicious", 77.5
        inv.findings_json = {"regions": [{"id": 1}], "nested": {"a": [1, 2, 3]}}
        inv.visualization_paths = {"overlay": "overlay.png"}
        db.commit()
        inv_id = inv.id
        db.close()
        self.database.engine.dispose()                       # simulates restarting the application
        db2 = self.database.SessionLocal()
        again = self.repository.get_investigation(db2, inv_id)
        self.assertEqual((again.original_filename, again.assessment, again.suspicion_score), ("persist.jpg", "suspicious", 77.5))
        self.assertEqual(again.findings_json["nested"]["a"], [1, 2, 3])
        self.assertEqual(again.visualization_paths, {"overlay": "overlay.png"})
        db2.close()

    def test_history_search_filter_sort_and_delete(self):
        db = self.database.SessionLocal()
        a = self._make(db, "alpha_test_one.jpg")
        b = self._make(db, "beta_test_two.jpg")
        for inv, assessment, kind in ((a, "suspicious", "splicing"), (b, "no_evidence", "full")):
            inv.status, inv.assessment, inv.analysis_type = "completed", assessment, kind
        db.commit()
        rows, total = self.repository.list_investigations(db, search="ALPHA_TEST")
        self.assertEqual([r.id for r in rows], [a.id])
        rows, _ = self.repository.list_investigations(db, search="test", assessment="no_evidence")
        self.assertEqual([r.id for r in rows], [b.id])
        rows, _ = self.repository.list_investigations(db, search="test", analysis_type="splicing")
        self.assertEqual([r.id for r in rows], [a.id])
        newest, _ = self.repository.list_investigations(db, search="_test_", sort="newest")
        oldest, _ = self.repository.list_investigations(db, search="_test_", sort="oldest")
        self.assertEqual([r.id for r in newest], [r.id for r in reversed(oldest)])
        rows, _ = self.repository.list_investigations(db, search="100%")           # wildcard is escaped
        self.assertEqual(rows, [])
        stored = a.stored_filename
        self.repository.delete_investigation(db, a)
        self.assertIsNone(self.repository.get_investigation(db, a.id))
        self.assertFalse((self.config.UPLOAD_DIR / stored).exists())
        db.close()

    def test_dashboard_numbers_come_from_the_database(self):
        db = self.database.SessionLocal()
        self.repository.clear_all(db)
        self.assertEqual(self.repository.dashboard_stats(db)["total_analyzed"], 0)
        specs = [("suspicious", "splicing", 2.0), ("suspicious", "copy_move", 4.0), ("no_evidence", "none", 3.0),
                 ("inconclusive", "object_removal", 5.0)]
        for assessment, cat, dur in specs:
            inv = self._make(db)
            inv.status, inv.assessment, inv.category_key, inv.duration_seconds = "completed", assessment, cat, dur
            db.commit()
        stats = self.repository.dashboard_stats(db)
        self.assertEqual((stats["total_analyzed"], stats["potentially_manipulated"], stats["authentic_looking"],
                          stats["inconclusive"]), (4, 2, 1, 1))
        self.assertEqual(stats["average_duration_seconds"], 3.5)
        self.assertEqual({d["key"]: d["count"] for d in stats["type_distribution"]},
                         {"splicing": 1, "copy_move": 1, "none": 1, "object_removal": 1})
        self.assertEqual(len(stats["monthly"]), 12)
        self.assertEqual(stats["monthly"][-1]["total"], 4)
        self.assertEqual(len(stats["recent"]), 4)
        self.assertEqual(self.repository.clear_all(db), 4)
        db.close()

    def test_stale_processing_records_are_failed_on_startup(self):
        db = self.database.SessionLocal()
        inv = self._make(db)
        inv.status = "processing"
        db.commit()
        self.assertGreaterEqual(self.repository.mark_stale_processing(db), 1)
        self.assertEqual(self.repository.get_investigation(db, inv.id).status, "failed")
        self.repository.delete_investigation(db, inv)
        db.close()

    def test_id_validation_blocks_path_tricks(self):
        self.assertFalse(self.storage.is_valid_id("../../etc/passwd"))
        self.assertFalse(self.storage.is_valid_id("IG-123"))
        self.assertTrue(self.storage.is_valid_id("IG-0123456789"))
        self.assertIsNone(self.storage.resolve_under(self.config.UPLOAD_DIR, "../imageguard.db"))


if __name__ == "__main__":
    unittest.main()
