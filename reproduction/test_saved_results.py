#!/usr/bin/env python3
"""Bounded unit/fixture checks; no R analysis or scientific execution."""
import unittest,tempfile,json,csv,os
from pathlib import Path
from unittest.mock import patch
import validate_saved_results as v
import run_saved_results as driver
class Tests(unittest.TestCase):
    def test_duplicate(self):
        with self.assertRaises(v.ValidationError):v.unique([{'x':'a'},{'x':'a'}],['x'],'fixture')
    def test_undefined(self):
        r=dict(tp='0',fp='0',fn='0',total='5',support='0',predicted_count='0',precision='',recall='',f1='',precision_reason='ZERO_PREDICTED_POSITIVES',recall_reason='NO_POSITIVE_TRUTH_SUPPORT',f1_reason='NO_POSITIVE_TRUTH_SUPPORT')
        self.assertEqual(v.metrics(r),dict(precision=None,recall=None,f1=None))
        r['f1']='0'
        with self.assertRaises(v.ValidationError):v.metrics(r)
    def test_bad_confusion(self):
        with self.assertRaises(v.ValidationError):v.metrics(dict(tp='4',fp='2',fn='2',total='5'))
    def test_tolerance(self):
        v.close(0.5,0.5+1e-14,'serialization')
        with self.assertRaises(v.ValidationError):v.close(0.5,0.51,'changed measurement')
    def test_existing_evidence_protected(self):
        for p in [driver.ROOT,driver.ROOT/'analysis/final-dissertation',driver.ROOT/'analysis/final-dissertation/data']:
            with self.assertRaises(v.ValidationError):driver.output_path(str(p))
    def test_new_evidence_child_protected(self):
        with self.assertRaises(v.ValidationError):driver.output_path(str(driver.ROOT/'analysis/new-output-forbidden'))
    def test_new_external_output(self):
        with tempfile.TemporaryDirectory() as d:self.assertEqual(driver.output_path(str(Path(d)/'new')),Path(d)/'new')
    def test_missing_rscript(self):
        with patch.dict(os.environ,{'REPORTING_RSCRIPT':'nonexistent-isonoise-Rscript-123'}):
            with self.assertRaisesRegex(v.ValidationError,'Rscript is unavailable'):driver.environment()
    def test_corrupt_input_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);(r/'reproduction').mkdir();(r/'input.csv').write_text('a\nwrong\n')
            (r/'reproduction/inputs.json').write_text(json.dumps({'files':[{'path':'input.csv','bytes':8,'sha256':'0'*64}]}))
            with self.assertRaisesRegex(v.ValidationError,'input integrity'):v.validate(r)
    def test_generated_table_comparator_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'repo';out=Path(d)/'out';(root/'reproduction').mkdir(parents=True);(out/'tables').mkdir(parents=True)
            p=out/'tables/example.csv';p.write_text('id,n,mean,missing\na,2,0.5,\n')
            entry={'path':'tables/example.csv','method':'exact_csv_bytes','sha256':v.sha(p),'records':1}
            (root/'reproduction/comparison_inventory.json').write_text(json.dumps({'artifacts':[entry]}))
            self.assertEqual(v.validate_outputs(root,out)['status'],'PASS')
            p.write_text('id,n,mean,missing\na,2,0.5,0\n')
            with self.assertRaises(v.ValidationError):v.validate_outputs(root,out)
    def test_lossless_gzip(self):
        import gzip,hashlib
        from saved_artifacts import read_input
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);original=b'a,b\r\n1,\r\n';packed=gzip.compress(original,mtime=0);(root/'x.csv.gz').write_bytes(packed)
            e={'path':'x.csv','bytes':len(original),'sha256':hashlib.sha256(original).hexdigest(),'stored_path':'x.csv.gz','stored_bytes':len(packed),'stored_sha256':hashlib.sha256(packed).hexdigest(),'compression':'gzip'}
            self.assertEqual(read_input(root,e),original)
            e['sha256']='0'*64
            with self.assertRaises(ValueError):read_input(root,e)
    def test_bad_compressed_hash(self):
        from saved_artifacts import read_input
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'x.gz').write_bytes(b'not gzip')
            with self.assertRaises(ValueError):read_input(root,{'path':'x','bytes':1,'sha256':'0'*64,'stored_path':'x.gz','stored_bytes':8,'stored_sha256':'0'*64,'compression':'gzip'})
    def test_transport_path_safety(self):
        from saved_artifacts import read_input
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):read_input(Path(d),{'path':'../escape','bytes':1,'sha256':'0'*64})
    def test_pdf_date_and_drawing_fingerprint(self):
        from pdf_fingerprint import fingerprint
        a=b"%PDF-1.7\n1 0 obj\n<< /CreationDate (D:20260101) /Title (same) >>\nendobj\n2 0 obj\n(draw x=1)\nendobj\n"
        self.assertEqual(fingerprint(a),fingerprint(a.replace(b'20260101',b'20261210')))
        self.assertNotEqual(fingerprint(a),fingerprint(a.replace(b'x=1',b'x=2')))
if __name__=='__main__':unittest.main()
