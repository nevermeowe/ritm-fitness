"""Проверки имитации, сохранения и вычислений приложения «Ритм»."""
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
import json
import statistics
import tempfile
import unittest
from fitness_core import FitnessStore, simulate_day, validate_profile

NOW = datetime(2026,12,5,15,12)

class FitnessTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.path=Path(self.folder.name)/'fitness_data.json'
        self.store=FitnessStore(self.path)
        self.store.sync(NOW)

    def tearDown(self):
        self.folder.cleanup()

    def test_initial_30_days(self):
        self.assertEqual(len(self.store.data['days']),30)
        old=[v for k,v in self.store.data['days'].items() if k != NOW.date().isoformat()]
        self.assertTrue(all(len(v['pulse'])==48 for v in old))
        today=self.store.data['days'][NOW.date().isoformat()]
        self.assertEqual(today['pulse'][-1]['time'],'15:00')
        self.assertEqual(len(today['pulse']),31)

    def test_no_future_samples(self):
        for hour in [0,5,12,23]:
            at=NOW.replace(hour=hour,minute=12)
            row=simulate_day(at.date(),at)
            self.assertTrue(all(p['time'] <= at.strftime('%H:%M') for p in row['pulse']))

    def test_every_30_minutes(self):
        day=simulate_day(NOW.date()-timedelta(days=1),NOW)
        self.assertEqual([p['time'] for p in day['pulse']],
                         [f'{h:02d}:{m:02d}' for h in range(24) for m in [0,30]])

    def test_repeat_sync_is_idempotent(self):
        before=deepcopy(self.store.data)
        added=self.store.sync(NOW)
        self.assertEqual(added,0)
        self.assertEqual(before,self.store.data)

    def test_manual_entries_preserved(self):
        self.store.save_manual('68,5','1250',NOW.date())
        self.store.sync(NOW.replace(hour=18))
        row=self.store.data['days'][NOW.date().isoformat()]
        self.assertEqual(row['weight_kg'],68.5)
        self.assertEqual(row['water_ml'],1250)

    def test_restart_roundtrip(self):
        profile=dict(name='Екатерина',age='20',height_cm='168',weight_kg='64,2',step_goal='9000',sleep_goal='7,5')
        self.store.update_profile(profile,NOW.date())
        self.store.save_manual('64,1','1500',NOW.date())
        loaded=FitnessStore(self.path)
        self.assertEqual(loaded.data,self.store.data)
        self.assertEqual(loaded.profile['name'],'Екатерина')

    def test_sync_missed_days(self):
        later=NOW+timedelta(days=5)
        self.assertEqual(self.store.sync(later),5)
        self.assertEqual(len(self.store.period(30,later.date())),30)
        row=self.store.data['days'][NOW.date().isoformat()]
        self.assertEqual(len(row['pulse']),48)
        self.assertTrue(row['complete'])

    def test_midnight_finalizes_steps_even_after_48th_sample(self):
        late=NOW.replace(hour=23,minute=40)
        self.store.sync(late)
        key=late.date().isoformat()
        partial=self.store.data['days'][key]['steps']
        self.assertEqual(len(self.store.data['days'][key]['pulse']),48)
        self.store.sync(late+timedelta(minutes=30))
        self.assertGreater(self.store.data['days'][key]['steps'],partial)
        self.assertTrue(self.store.data['days'][key]['complete'])

    def test_simulation_has_night_and_weekend_pattern(self):
        work,weekend,night,daytime=[],[],[],[]
        for key,row in self.store.data['days'].items():
            day=datetime.fromisoformat(key).date()
            if day==NOW.date():continue
            (weekend if day.weekday()>=5 else work).append(row['steps'])
            for p in row['pulse']:
                hour=int(p['time'][:2])
                (night if hour<7 or hour>=22 else daytime).append(p['bpm'])
        self.assertGreater(statistics.mean(weekend),statistics.mean(work))
        self.assertLess(statistics.mean(night),statistics.mean(daytime))

    def test_today_metrics(self):
        summary=self.store.today_summary(NOW.date())
        steps=summary['steps']
        self.assertAlmostEqual(summary['km'],steps*170*.415/100000)
        self.assertAlmostEqual(summary['calories'],steps*.04)
        self.assertAlmostEqual(summary['percent'],steps/10000*100)

    def test_statistics_match_raw_values(self):
        for period in [7,30]:
            rows=self.store.period(period,NOW.date())
            stats=self.store.statistics(period,NOW.date())
            steps=[r['steps'] for _,r in rows]
            pulse=[p['bpm'] for _,r in rows for p in r['pulse']]
            sleep=[r['sleep_hours'] for _,r in rows]
            for label,values in [('steps',steps),('pulse',pulse),('sleep',sleep)]:
                self.assertAlmostEqual(stats[label]['mean'],sum(values)/len(values))
                self.assertEqual(stats[label]['min'],min(values))
                self.assertEqual(stats[label]['max'],max(values))
            self.assertEqual(stats['best_steps'],max(steps))

    def test_streak_uses_yesterday_if_today_pending(self):
        today=NOW.date()
        for i in range(5):
            self.store.data['days'][(today-timedelta(days=i)).isoformat()]['steps']=11000
        self.store.data['days'][(today-timedelta(days=5)).isoformat()]['steps']=1
        self.store.data['days'][today.isoformat()]['steps']=100
        self.assertEqual(self.store.statistics(7,today)['streak'],4)
        self.store.data['days'][today.isoformat()]['steps']=11000
        self.assertEqual(self.store.statistics(7,today)['streak'],5)

    def test_invalid_manual_does_not_change_data(self):
        before=deepcopy(self.store.data)
        for weight,water in [('nan','100'),('70','-1'),('70','12.5'),('abc','500'),('1','500')]:
            with self.assertRaises(ValueError):self.store.save_manual(weight,water,NOW.date())
            self.assertEqual(self.store.data,before)

    def test_profile_validation(self):
        for key,bad in [('name',''),('age','4.5'),('height_cm','0'),('weight_kg','inf'),('step_goal','0'),('sleep_goal','30')]:
            values=dict(self.store.profile);values[key]=bad
            with self.assertRaises(ValueError):validate_profile(values)

    def test_empty_weight_is_not_fake_history(self):
        self.assertTrue(all(v['weight_kg'] is None for v in self.store.data['days'].values()))
        self.store.save_manual('','0',NOW.date())
        self.assertIsNone(self.store.data['days'][NOW.date().isoformat()]['weight_kg'])

    def test_corrupt_json_preserved(self):
        self.path.write_text('{broken',encoding='utf-8')
        with self.assertRaises(ValueError):FitnessStore(self.path)
        self.assertEqual(self.path.read_text(),'{broken')

if __name__=='__main__':
    unittest.main(verbosity=2)
