from copy import deepcopy
from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fitness_core import FitnessStore

class SaveFailureTests(unittest.TestCase):
    def test_all_mutations_roll_back_and_retry(self):
        now=datetime(2026,12,5,12)
        with tempfile.TemporaryDirectory() as folder:
            store=FitnessStore(Path(folder)/'data.json');store.sync(now)
            for operation in [lambda:store.update_profile(dict(store.profile,name='Новое имя'),now.date()),
                              lambda:store.save_manual('66','1700',now.date()),
                              lambda:store.sync(now.replace(day=6))]:
                previous=deepcopy(store.data);saved=store.path.read_bytes()
                with patch('fitness_core.os.replace',side_effect=PermissionError('Запись запрещена')):
                    with self.assertRaises(PermissionError):operation()
                self.assertEqual(store.data,previous)
                self.assertEqual(store.path.read_bytes(),saved)
                operation()
                self.assertEqual(FitnessStore(store.path).data,store.data)

if __name__=='__main__':unittest.main(verbosity=2)
