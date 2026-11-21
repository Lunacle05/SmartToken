import unittest
from syh.walkthrough import build_report


class WalkthroughTests(unittest.TestCase):
    def test_manual_examples_match_independent_reference_and_solver(self):
        report = build_report()
        self.assertTrue(report['passed'])
        self.assertEqual(len(report['examples']), 4)
        self.assertTrue(all(len(row['independent_allocations']) == 5 for row in report['examples']))


if __name__ == '__main__': unittest.main()
