"""Disposable authorization and split-boundary tests; no production execution."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
V2 = ROOT / 'assessments/final-production-authorization-v2-20261106'
sys.path[:0] = [str(HERE), str(V2), str(ROOT), str(ROOT / 'src')]

import engineering_v3
import production_v3
from tools.expanded_v7.packaging import source_input, verify_split
from tools.expanded_v13.common import read, sha
from production_v2 import authorize as authorize_v2
from string_isonoise.grammar2fix.evidence_loader import load_evidence


class ContinuationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = read(HERE / 'production_plan.json')
        cls.target = next(x for x in cls.plan['fresh'] if x['subject'][1] == '133-A-bug-18285631-18285709')
        cls.subject = next(x for x in read(production_v3.BASE / 'bound_source_subjects.json')['subjects']
                           if x['subject_identifier'] == cls.target['subject'][1])
        cls.split = production_v3.bound_split(cls.target['subject'])
        cls.authorization = HERE / 'AUTH_V3_RESEARCHER_APPROVAL_PENDING.json'

    def request(self):
        return dict(subject=self.subject, split=self.split, output=self.target['output'],
                    scope='PROVISIONAL_PRODUCTION_TRAIN_ONLY_NOT_APPROVED',
                    resources=engineering_v3.POLICY,
                    run_id='v11-production-candidate-v13-final-selection-test',
                    compiler=self.target['compiler'], domain=self.target['domain'],
                    authorization=str(self.authorization), authorization_sha256=sha(self.authorization),
                    generator_version=engineering_v3.VERSION)

    def test_133a_exact_amendment_and_guard(self):
        original = next(x for x in read(production_v3.BASE / 'bound_splits.json')['subjects']
                        if x['subject_identifier'] == self.target['subject'][1])
        removed = [x for x in original['validation'] if x not in self.split['validation']]
        self.assertEqual([Path(x['input_path']).name for x in removed],
                         ['heldout-input-pos60', 'heldout-input-pos61', 'heldout-input-pos62'])
        self.assertEqual(self.split['training'], original['training'])
        self.assertEqual(self.split['protected_failing_input'], original['protected_failing_input'])
        self.assertEqual((len(self.split['validation']),
                          sum(x['label'] == 'PASS' for x in self.split['validation']),
                          sum(x['label'] == 'FAIL' for x in self.split['validation'])), (76, 66, 10))
        verify_split(self.subject, self.split)
        for row in self.split['training'] + self.split['validation'] + [self.split['protected_failing_input']]:
            self.assertTrue(engineering_v3.read_domain(source_input(row), self.target['domain']['reads']))
        for row in removed:
            self.assertEqual(len(source_input(row)[0].encode()), 100)
            self.assertFalse(engineering_v3.read_domain(source_input(row), self.target['domain']['reads']))
        self.assertTrue(engineering_v3.read_domain(('x' * 99,), self.target['domain']['reads']))
        self.assertFalse(engineering_v3.read_domain(('x' * 100,), self.target['domain']['reads']))
        old_attempt = V2.parents[1] / 'data/expanded-production-candidates-v11/final-selection-98-auth-v2-20261106/subjects/023-ee3ebbd3c75896e5926f'
        generated = load_evidence(old_attempt / 'evidence').T
        self.assertEqual(len(generated), 27)
        self.assertTrue(all(engineering_v3.read_domain(x, self.target['domain']['reads']) for x in generated))
        self.assertFalse(set(generated) & {source_input(x) for x in self.split['validation']})

    def test_complete_plan_and_create_only_namespace(self):
        self.assertEqual((len(self.plan['reuse']), len(self.plan['fresh'])), (23, 75))
        identities = [tuple(x['subject']) for x in self.plan['reuse'] + self.plan['fresh']]
        self.assertEqual(len(set(identities)), 98)
        self.assertFalse(production_v3.OUTPUT.exists())
        for x in self.plan['reuse']:
            self.assertEqual(sha(Path(x['package']) / 'package_manifest.json'), x['manifest_sha256'])

    def test_real_worker_dispatch_with_bound_request_no_execution(self):
        r = self.request()
        production_v3.validate_request(r)
        with tempfile.TemporaryDirectory() as tmp:
            request_path = Path(tmp) / 'request.json'
            request_path.write_text(json.dumps(r))
            with patch.object(production_v3, 'authorize') as auth, \
                 patch.object(engineering_v3, 'create') as create, \
                 patch('tools.expanded_v13.resources.limits'):
                engineering_v3.worker(request_path, 'auth_preflight')
                auth.assert_called_once_with(r['authorization'])
                create.assert_called_once()
                self.assertEqual(create.call_args.args[1]['result']['status'],
                                 'AUTHORIZED_REQUEST_ONLY_NO_SOURCE_EXECUTION')

    def test_request_tampering_rejected(self):
        base = self.request()
        changes = [dict(output='/tmp/unauthorized'), dict(generator_version='old'),
                   dict(compiler='gcc'), dict(resources={}), dict(domain=None)]
        for change in changes:
            bad = dict(base, **change)
            with self.assertRaises(ValueError):
                production_v3.validate_request(bad)
        bad = copy.deepcopy(base)
        bad['split']['validation'].append(read(production_v3.BASE / 'bound_splits.json')['subjects'][0]['validation'][0])
        with self.assertRaises(ValueError):
            production_v3.validate_request(bad)

    def test_authorization_pending_and_wrong_campaign_rejected(self):
        with self.assertRaisesRegex(ValueError, 'pending researcher approval'):
            production_v3.authorize(self.authorization)
        with self.assertRaises(ValueError):
            production_v3.authorize(V2 / 'AUTH_V2_RESEARCHER_APPROVAL_PENDING.json')
        self.assertIsNotNone(authorize_v2(V2 / 'AUTH_V2_RESEARCHER_APPROVAL_PENDING.json'))

    def test_authorization_fingerprint_and_resource_tampering_rejected(self):
        original = read(self.authorization)
        for mutate in (
            lambda x: x.update(configuration_sha256='0' * 64),
            lambda x: x['configuration'].update(generator_version='wrong'),
            lambda x: x['configuration']['bindings']['generation_resources.json'].update(sha256='0' * 64),
        ):
            bad = copy.deepcopy(original)
            mutate(bad)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'test-only-unapproved.json'
                path.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    production_v3.authorize(path)


if __name__ == '__main__':
    unittest.main()
