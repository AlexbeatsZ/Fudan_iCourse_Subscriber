import unittest
from src.runtime.batch import select_batch


class BatchTests(unittest.TestCase):
    def test_bound_preserves_pending_order_and_zero_means_all(self):
        pending=list(range(27))
        self.assertEqual(select_batch(pending,4),[0,1,2,3])
        self.assertEqual(select_batch(pending,0),pending)
        self.assertEqual(len(pending),27)
    def test_invalid_limit_fails_before_prefetch(self):
        for invalid in ('bad',-1,101):
            with self.assertRaises(ValueError):select_batch([1],invalid)


if __name__=='__main__':unittest.main()
