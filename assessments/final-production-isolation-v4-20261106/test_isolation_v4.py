"""Disposable V4 controller tests; never run production scientific subjects."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(HERE),str(ROOT/'assessments/final-production-authorization-v2-20261106'),str(ROOT),str(ROOT/'src')]
import engineering_v4
import isolation_v4 as iso
import production_v4 as prod
from tools.expanded_v13.common import read,sha


class IsolationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan=read(HERE/'production_plan.json')
        cls.manifest=read(prod.BASE/'FINAL_STRING_ISONOISE_SUBJECT_MANIFEST.json')
        cls.authorization=HERE/'AUTH_V4_RESEARCHER_APPROVAL_PENDING.json'

    def test_preflight_all_98(self):
        result=iso.preflight(self.plan)
        self.assertEqual((result['status'],result['subjects'],result['configurations'],result['recorded_domain_conflicts']),
                         ('PASS',98,93,[]))
        self.assertEqual((len(self.plan['reuse']),len(self.plan['fresh'])),(23,75))
        self.assertFalse(prod.OUTPUT.exists())

    def test_separate_streams_and_finite_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            out,err=Path(tmp)/'out',Path(tmp)/'err'
            result=iso.run_separate([sys.executable,'-c',"import sys;print('OUT');print('ERR',file=sys.stderr)"],out,err,3)
            self.assertEqual(result['status'],'COMPLETED')
            self.assertEqual(out.read_text().strip(),'OUT')
            self.assertEqual(err.read_text().strip(),'ERR')
            timed=iso.run_separate([sys.executable,'-c','import time;time.sleep(2)'],Path(tmp)/'out2',Path(tmp)/'err2',.02)
            self.assertEqual(timed['status'],'TIMEOUT')

    def test_subject_failure_categories_and_shared_stops(self):
        self.assertEqual(iso.failure_category('audit',{'status':'PROCESS_FAILED'},
                         {'execution':{'status':'INVALID_INPUT'}}),'FAILED_GUARD')
        self.assertEqual(iso.failure_category('learn',{'status':'TIMEOUT'},{}),'FAILED_TIMEOUT')
        self.assertEqual(iso.failure_category('build',{'status':'PROCESS_FAILED'},{}),'FAILED_COMPILATION')
        self.assertEqual(iso.failure_category('audit',{'status':'PROCESS_FAILED'},
                         {'reason':'Validation split mismatch'}),'FAILED_VALIDATION')
        self.assertEqual(iso.failure_category('audit',{'status':'PROCESS_FAILED'},
                         {'reason':'Incomplete noise assignments'}),'FAILED_NOISE')
        self.assertEqual(iso.failure_category('verification',{'status':'PROCESS_FAILED'},{}),'FAILED_VERIFICATION')
        self.assertEqual(iso.failure_category('learn',{'status':'PROCESS_FAILED','returncode':-11},{}),'FAILED_EXECUTION')
        self.assertTrue(iso.shared_failure({'status':'LAUNCH_ERROR'},{}))
        self.assertTrue(iso.shared_failure({'status':'PROCESS_FAILED'},{}))
        self.assertFalse(iso.shared_failure({'status':'PROCESS_FAILED','returncode':-11},{}))
        self.assertTrue(iso.shared_failure({'status':'PROCESS_FAILED'},
                        {'reason':'No space left on device'}))
        self.assertFalse(iso.shared_failure({'status':'PROCESS_FAILED'},
                         {'execution':{'status':'INVALID_INPUT'},'reason':'Unlabelled INVALID_INPUT'}))

    def test_real_worker_authorization_dispatch_without_source_execution(self):
        target=next(x for x in self.plan['fresh'] if x['subject'][1]=='133-A-bug-18285631-18285709')
        subject=next(x for x in read(prod.BASE/'bound_source_subjects.json')['subjects']
                     if x['subject_identifier']==target['subject'][1])
        req=dict(subject=subject,split=prod.bound_split(target['subject']),output=target['output'],
                 scope='PROVISIONAL_PRODUCTION_TRAIN_ONLY_NOT_APPROVED',resources=engineering_v4.POLICY,
                 compiler=target['compiler'],domain=target['domain'],generator_version=engineering_v4.VERSION,
                 authorization=str(self.authorization),authorization_sha256=sha(self.authorization))
        prod.validate_request(req)
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'request.json';file.write_text(json.dumps(req))
            with patch.object(prod,'authorize') as authorize,patch.object(engineering_v4,'create') as create,\
                 patch('tools.expanded_v13.resources.limits'):
                engineering_v4.worker(file,'auth_preflight')
                authorize.assert_called_once_with(req['authorization'])
                self.assertEqual(create.call_args.args[1]['result']['status'],
                                 'AUTHORIZED_REQUEST_ONLY_NO_SOURCE_EXECUTION')

    def test_subject_guard_failure_saves_terminal_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=dict(self.plan['fresh'][0],output=str(Path(tmp)/'subject-attempt'))
            def rejected(command,stdout,stderr,timeout):
                folder=Path(target['output'])
                (folder/'prepare_result.json').write_text(json.dumps(dict(status='UNLABELLED_FAILURE',
                    reason='Unlabelled INVALID_INPUT: RECORDED_SOURCE_READ_DOMAIN_REJECTION',label=None,
                    execution=dict(status='INVALID_INPUT',input=['x'*100],label=None,program_executed=False))))
                Path(stdout).write_text('')
                Path(stderr).write_text('guard rejection')
                return dict(status='PROCESS_FAILED',returncode=1,timeout_seconds=timeout,
                            stdout=str(stdout),stderr=str(stderr))
            with patch.object(prod,'authorize'),patch.object(iso,'run_separate',side_effect=rejected):
                row=iso._fresh_row(target,0,self.manifest,self.authorization)
            self.assertEqual((row['status'],row['failed_stage'],row['failing_input_utf8_bytes']),
                             ('FAILED_GUARD','prepare',100))
            self.assertEqual(row['verified_noise_assignments'],0)
            self.assertTrue((Path(target['output'])/'subject_failure.json').exists())
            self.assertEqual(read(Path(target['output'])/'subject_failure.json')['semantic_label'],None)

    def test_worker_request_rejects_changed_output_domain_and_resources(self):
        target=self.plan['fresh'][0]
        subject=next(x for x in read(prod.BASE/'bound_source_subjects.json')['subjects']
                     if [x['benchmark_family'],x['subject_identifier']]==target['subject'])
        base=dict(subject=subject,split=prod.bound_split(target['subject']),output=target['output'],
                  scope='PROVISIONAL_PRODUCTION_TRAIN_ONLY_NOT_APPROVED',resources=engineering_v4.POLICY,
                  compiler=target['compiler'],domain=target['domain'],generator_version=engineering_v4.VERSION,
                  authorization=str(self.authorization),authorization_sha256=sha(self.authorization))
        prod.validate_request(base)
        for change in (dict(output='/tmp/unbound-subject'),dict(domain=None),dict(resources={}),
                       dict(generator_version='old')):
            with self.assertRaises(ValueError):prod.validate_request(dict(base,**change))

    def test_authorization_pending_and_wrong_campaign_rejected(self):
        with self.assertRaisesRegex(ValueError,'pending researcher approval'):
            prod.authorize(self.authorization)
        with self.assertRaises(ValueError):
            prod.authorize(ROOT/'assessments/final-production-boundary-v3-20261106/AUTH_V3_RESEARCHER_APPROVAL_PENDING.json')
        original=read(self.authorization)
        for modify in (lambda x:x.update(configuration_sha256='0'*64),
                       lambda x:x['configuration'].update(failure_policy='STOP_ON_SUBJECT_FAILURE'),
                       lambda x:x['configuration']['bindings']['generation_resources.json'].update(sha256='0'*64)):
            bad=copy.deepcopy(original);modify(bad)
            with tempfile.TemporaryDirectory() as tmp:
                file=Path(tmp)/'test-only-unapproved.json';file.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):prod.authorize(file)

    def test_one_failure_does_not_stop_disposable_98_entry_campaign(self):
        reused=[]
        for target in self.plan['reuse']:
            row=iso._entry(target,self.manifest,'REUSED_'+target['kind'])
            row.update(status='VERIFIED',verified_noise_assignments=90)
            reused.append(row)
        attempts=[]
        def simulate(target,index,manifest,path):
            row=iso._entry(target,manifest,'FRESH')
            row.update(status='FAILED_GUARD' if index==0 else 'VERIFIED',
                       verified_noise_assignments=0 if index==0 else 90)
            attempts.append(tuple(target['subject']))
            return row
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'create-only-campaign'
            with patch.object(prod,'OUTPUT',output),patch.object(prod,'check',return_value={}),\
                 patch.object(prod,'authorize'),patch.object(iso,'_reuse_rows',return_value=reused),\
                 patch.object(iso,'_fresh_row',side_effect=simulate),\
                 patch.object(iso,'historical_snapshot',return_value={'fixture':'unchanged'}),\
                 patch.object(iso,'preflight',return_value={'recorded_domain_conflicts':[]}):
                result=iso.generate(self.authorization)
            self.assertEqual((len(attempts),result['status'],result['verified'],result['failed'],result['not_attempted']),
                             (75,'ALL_SUBJECTS_ACCOUNTED',97,1,0),read(output/'ALL_98_PRODUCTION_OUTCOMES.json')['campaign_fatal_blocker'])
            report=read(output/'ALL_98_PRODUCTION_OUTCOMES.json')
            self.assertEqual((len(report['subjects']),report['total_verified_noise_assignments']), (98,8730))
            self.assertEqual(len((output/'OUTCOME_EVENTS_APPEND_ONLY.jsonl').read_text().splitlines()),98)
            self.assertTrue((output/'ALL_98_FAILED_SUBJECTS.csv').exists())
            self.assertTrue((output/'ALL_98_PRODUCTION_OUTCOME_REPORT.md').exists())

    def test_existing_output_cannot_be_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(prod,'OUTPUT',Path(tmp)),patch.object(prod,'check',return_value={}),\
                 patch.object(iso,'historical_snapshot',return_value={'fixture':'unchanged'}):
                with self.assertRaises(FileExistsError):iso.generate(self.authorization)
            with patch.object(prod,'OUTPUT',Path(tmp)),patch.object(prod,'authorize'):
                with self.assertRaisesRegex(ValueError,'already exists'):
                    prod.check(self.authorization,new_attempt=True)

    def test_shared_failure_stops_campaign_and_accounts_for_unattempted(self):
        reused=[]
        for target in self.plan['reuse']:
            row=iso._entry(target,self.manifest,'REUSED_'+target['kind'])
            row.update(status='VERIFIED',verified_noise_assignments=90)
            reused.append(row)
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'fatal-campaign'
            with patch.object(prod,'OUTPUT',output),patch.object(prod,'check',return_value={}),\
                 patch.object(prod,'authorize'),patch.object(iso,'_reuse_rows',return_value=reused),\
                 patch.object(iso,'_fresh_row',side_effect=iso.CampaignStop('shared dependency failure')),\
                 patch.object(iso,'historical_snapshot',return_value={'fixture':'unchanged'}),\
                 patch.object(iso,'preflight',return_value={'recorded_domain_conflicts':[]}):
                result=iso.generate(self.authorization)
            self.assertEqual(result['status'],'CAMPAIGN_WIDE_STOP')
            self.assertEqual(result['not_attempted'],75)
            self.assertEqual(len(read(output/'ALL_98_PRODUCTION_OUTCOMES.json')['subjects']),98)
            self.assertTrue((output/'CAMPAIGN_WIDE_STOP.json').exists())


if __name__=='__main__':unittest.main()
