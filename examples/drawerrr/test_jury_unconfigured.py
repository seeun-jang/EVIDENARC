"""Ensure the one-command launcher delegates to official scoring unchanged."""
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import run_jury_unconfigured as launcher

class LauncherTests(unittest.TestCase):
    def test_all_checks_and_no_ambient_authority(self):
        root=Path('/inputs').resolve()
        out=Path('/results/jury').resolve()
        with patch.dict(os.environ,{'PYTHONPATH':'untrusted','EVIDENARC_TRUSTED_CAPABILITY_BUNDLE':'untrusted'}), patch.object(launcher.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as run:
            self.assertEqual(launcher.verify(root,out,all_checks=True),0)
        self.assertEqual(run.call_count,5)
        args=[call.args[0] for call in run.call_args_list]
        self.assertTrue(args[0][1].endswith('run_jury_candidate.py'))
        self.assertTrue(args[1][1].endswith('run_jury_fresh.py'))
        self.assertTrue(args[2][1].endswith('run_jury_generalization.py'))
        self.assertTrue(args[3][1].endswith('run_jury_holdout_rounds.py'))
        self.assertEqual(args[4][1:4],['-m','unittest','discover'])
        for call in run.call_args_list:
            env=call.kwargs['env']
            self.assertNotIn('EVIDENARC_TRUSTED_CAPABILITY_BUNDLE',env)
            self.assertEqual(env['PYTHONPATH'],os.pathsep.join(str(root/n/'src') for n in ('core','latest')))
            self.assertEqual(env['DRAWERRR_NO_NETWORK'],'1')
        self.assertEqual(run.call_args_list[0].kwargs['cwd'],out.parent)

    def test_first_failure_is_propagated(self):
        with patch.object(launcher.subprocess,'run',side_effect=[SimpleNamespace(returncode=0),SimpleNamespace(returncode=2)]) as run:
            self.assertEqual(launcher.verify(Path('/inputs'),Path('/results/jury'),all_checks=True),2)
            self.assertEqual(run.call_count,2)

    def test_default_only_public_candidate(self):
        with patch.object(launcher.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as run:
            self.assertEqual(launcher.verify(Path('/inputs'),Path('/results/jury')),0)
            self.assertEqual(run.call_count,1)
