"""Synthetic review workflow tests; no real pool labels are opened."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify


class VerifyTests(unittest.TestCase):
    def setUp(self):
        selection = [dict(sample_id=f"coco-{i:012d}") for i in range(97)]
        self.rows = verify.blind_rows(selection)

    def answers(self, reviewer, value="no"):
        return {r["sample_id"]: dict(r, confirm=value) for r in verify.assigned_rows(self.rows, reviewer)}

    def test_blind_order_and_assignment(self):
        selection = [dict(sample_id=f"coco-{i:012d}") for i in reversed(range(97))]
        self.assertEqual(self.rows, verify.blind_rows(selection + selection[:3]))
        self.assertEqual(len(verify.assigned_rows(self.rows, "huy")), 54)
        self.assertEqual(len(verify.assigned_rows(self.rows, "quan")), 53)
        self.assertEqual(set(self.rows[0]), set(verify.REVIEW_FIELDS))
        self.assertTrue(all(not r["confirm"] for r in self.rows))

    def test_lock_failure_never_reads_pool(self):
        with patch.object(verify, "lock_check", side_effect=ValueError("No lock")), patch.object(verify, "evaluate") as evaluate:
            with self.assertRaises(ValueError):
                verify.sheet()
            evaluate.assert_not_called()

    def test_modified_locked_input_rejected(self):
        def fake_git(*args):
            if args[0] == "rev-parse":
                return b"fake-commit\n"
            if args[0] == "merge-base":
                return b""
            return b"original"
        with patch.object(verify, "git", side_effect=fake_git), patch.object(Path, "read_bytes", return_value=b"changed"):
            with self.assertRaisesRegex(ValueError, "Locked input differs"):
                verify.lock_check()

    def test_review_index_rejects_blanks_duplicates_and_wrong_identity(self):
        rows = verify.assigned_rows(self.rows, "quan")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review.csv"
            for broken in (rows, [dict(r, confirm="no") for r in rows] + [dict(rows[0], confirm="no")]):
                path.write_bytes(verify.csv_bytes(verify.REVIEW_FIELDS, broken))
                with self.assertRaises(ValueError):
                    verify.review_index(path, rows)
            filled = [dict(r, confirm="no") for r in rows]
            filled[0]["review_id"] = "wrong"
            path.write_bytes(verify.csv_bytes(verify.REVIEW_FIELDS, filled))
            with self.assertRaises(ValueError):
                verify.review_index(path, rows)
            filled = [dict(r, confirm="no", note='comma, newline\nquote"') for r in rows]
            path.write_bytes(verify.csv_bytes(verify.REVIEW_FIELDS, filled))
            self.assertEqual(len(verify.review_index(path, rows)), 53)

    def test_disagreement_requires_joint_resolution(self):
        huy, quan = self.answers("huy"), self.answers("quan")
        sid = self.rows[0]["sample_id"]
        huy[sid]["confirm"] = "yes"
        with self.assertRaises(ValueError):
            verify.resolve_reviews(self.rows, huy, quan, [])
        resolved = verify.resolve_reviews(self.rows, huy, quan,
                                          [dict(sample_id=sid, confirm="unsure", note="Joint review still unsure")])
        self.assertEqual(resolved[sid]["confirm"], "unsure")

    def test_unsure_and_incomplete_review_not_silent_false(self):
        huy, quan = self.answers("huy"), self.answers("quan")
        sid = self.rows[10]["sample_id"]
        huy[sid]["confirm"] = "unsure"
        with self.assertRaises(ValueError):
            verify.resolve_reviews(self.rows, huy, quan, [])
        del huy[sid]
        with self.assertRaises(ValueError):
            verify.resolve_reviews(self.rows, huy, quan, [])

    def test_complete_reviews_resolve_without_inventing_answers(self):
        result = verify.resolve_reviews(self.rows, self.answers("huy", "yes"), self.answers("quan", "yes"), [])
        self.assertEqual(len(result), 97)
        self.assertTrue(all(r["confirm"] == "yes" for r in result.values()))

    def test_merge_synthetic_complete_reviews_preserves_locked_rows(self):
        selection = [dict(method=method, rank=str(rank), sample_id=f"coco-{i:012d}")
                     for method, ids in (("baseline", range(50)), ("proposed", range(47, 97)))
                     for rank, i in enumerate(ids, 1)]
        evidence = {r["sample_id"]: dict(missed=[dict(id=i)], predictions=[])
                    for i, r in enumerate(self.rows)}
        evidence['coco-000000000000']['missed'] = []
        original_cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                verify.write_bytes(verify.SHEET, verify.csv_bytes(verify.REVIEW_FIELDS, self.rows))
                for who in ("huy", "quan"):
                    answers = list(self.answers(who, "yes").values())
                    verify.write_bytes(Path(f"artifacts/review_{who}.csv"), verify.csv_bytes(verify.REVIEW_FIELDS, answers))
                manifest = [dict(sample_id=r["sample_id"], rights_status="allowed", role="pool") for r in self.rows]
                verify.write_bytes(Path('data_manifest.csv'), verify.csv_bytes(list(manifest[0]), manifest))
                with patch.object(verify, 'lock_check'), patch.object(verify, 'selected_samples', return_value=selection), patch.object(verify, 'evaluate', return_value=evidence):
                    verify.merge()
                result = json.loads(Path('artifacts/results.json').read_bytes())
                self.assertEqual(result['baseline']['hits'], 49)
                self.assertEqual(result['proposed']['hits'], 50)
                self.assertEqual(result['overlap_images'], 3)
                self.assertAlmostEqual(result['difference_percentage_points'], 2)
                output = verify.read_csv(Path('evidence/selected.csv'))
                self.assertEqual([(r['method'], r['rank'], r['sample_id']) for r in output],
                                 [(r['method'], r['rank'], r['sample_id']) for r in selection])
            finally:
                os.chdir(original_cwd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
