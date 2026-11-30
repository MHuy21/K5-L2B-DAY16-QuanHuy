"""Synthetic protocol checks. Run: python scripts/test_matching.py"""
import csv
import tempfile
import unittest
from pathlib import Path

from matching import coco_to_xyxy, iou, load_predictions, match_persons, missed_small_persons


def gt(identifier=1, x=0, y=0, w=10, h=10, crowd=0, category=1):
    return dict(id=identifier, bbox=[x, y, w, h], category_id=category, iscrowd=crowd)


def pred(x1=0, y1=0, x2=10, y2=10, conf=0.9):
    return dict(conf=conf, x1=x1, y1=y1, x2=x2, y2=y2)


class MatchingTests(unittest.TestCase):
    def test_coordinate_conversion(self):
        self.assertEqual(coco_to_xyxy([2, 3, 5, 7]), (2, 3, 7, 10))

    def test_iou_geometry(self):
        self.assertEqual(iou((0, 0, 10, 10), (0, 0, 10, 10)), 1)
        self.assertEqual(iou((0, 0, 10, 10), (10, 0, 20, 10)), 0)
        self.assertEqual(iou((0, 0, 0, 0), (0, 0, 0, 0)), 0)

    def test_exact_match(self):
        self.assertEqual(missed_small_persons([gt()], [pred()]), [])

    def test_iou_boundary(self):
        self.assertEqual(len(missed_small_persons([gt()], [pred(x2=4.9)])), 1)
        self.assertEqual(missed_small_persons([gt()], [pred(x2=5)]), [])

    def test_two_gt_one_prediction(self):
        missed = missed_small_persons([gt(2), gt(1)], [pred()])
        self.assertEqual([g['id'] for g in missed], [2])

    def test_one_gt_two_predictions(self):
        self.assertEqual(len(match_persons([gt()], [pred(), pred(conf=0.8)])), 1)

    def test_height_boundaries(self):
        items = [gt(i, h=h) for i, h in enumerate([7, 8, 31, 32])]
        self.assertEqual([g['bbox'][3] for g in missed_small_persons(items, [])], [8, 31])

    def test_confidence_boundary(self):
        self.assertEqual(len(missed_small_persons([gt()], [pred(conf=0.29)])), 1)
        self.assertEqual(missed_small_persons([gt()], [pred(conf=0.30)]), [])

    def test_ignore_crowd_and_nonperson(self):
        self.assertEqual(missed_small_persons([gt(crowd=1), gt(category=2)], []), [])
        self.assertEqual(match_persons([gt(crowd=1), gt(category=2)], [pred()]), [])

    def test_empty_inputs(self):
        self.assertEqual(missed_small_persons([], [pred()]), [])
        self.assertEqual(missed_small_persons([], []), [])
        self.assertEqual(len(missed_small_persons([gt()], [])), 1)

    def test_match_all_heights_before_filtering(self):
        # Prediction fits the tall person best, but also overlaps the small one.
        tall, small = gt(1, h=40), gt(2, h=25)
        self.assertEqual([g['id'] for g in missed_small_persons(
            [tall, small], [pred(y2=40)])], [2])

    def test_greedy_confidence_order(self):
        # High-confidence broad box takes GT 1 first. Low-confidence box cannot
        # reuse it, leaving GT 2 unmatched; input order must not change this.
        items = [gt(1), gt(2, x=5)]
        low, high = pred(conf=0.4), pred(x2=15, conf=0.9)
        for predictions in ([low, high], [high, low]):
            self.assertEqual([g['id'] for g in missed_small_persons(items, predictions)], [2])

    def test_ties_are_deterministic(self):
        items = [gt(2), gt(1)]
        for ordered in (items, list(reversed(items))):
            self.assertEqual([g['id'] for g in missed_small_persons(ordered, [pred()])], [2])
        a, b = pred(x2=15), pred()
        for predictions in ([a, b], [b, a]):
            self.assertEqual(missed_small_persons([gt(1), gt(2, x=5)], predictions), [])

    def test_invalid_values(self):
        for box in ([0, 0, -1, 10], [0, 0, 10, float('nan')]):
            with self.assertRaises(ValueError):
                coco_to_xyxy(box)
        for confidence in (float('nan'), -1, 2):
            with self.assertRaises(ValueError):
                match_persons([gt()], [pred(conf=confidence)])

    def test_csv_preserves_images_without_predictions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            split, predictions = root/'split.csv', root/'preds.csv'
            split.write_text('sample_id,role,group_id\na,dev,unknown\nb,pool,unknown\nc,excluded,unknown\n', encoding='utf-8')
            with predictions.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(['sample_id', 'conf', 'x1', 'y1', 'x2', 'y2'])
                writer.writerow(['a', 0.9, 0, 0, 10, 10])
            loaded = load_predictions(predictions, split)
            self.assertEqual(set(loaded), {'a', 'b'})
            self.assertEqual(loaded['b'], [])
            self.assertEqual(loaded['a'][0]['conf'], 0.9)
            with predictions.open('a', encoding='utf-8') as stream:
                stream.write('c,0.9,0,0,10,10\n')
            with self.assertRaises(ValueError):
                load_predictions(predictions, split)


if __name__ == '__main__':
    unittest.main(verbosity=2)
