import json,sys,subprocess
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).parent))
from engineering import read_domain

@pytest.mark.parametrize('value,expected',[('a '+('z'*200),True),(' '+('z'*100),False),(' ',False),('\v\ta',True),('',False),('a\u00a0'+('x'*100),False)])
def test_single_scanf_consumed_token(value,expected):
 assert read_domain((value,),[dict(function='scanf',capacity_bytes=100)]) is expected

@pytest.mark.parametrize('value,expected',[('',True),('a\n'+('z'*200),True),('z'*99,True),('z'*100,False)])
def test_gets_consumed_line(value,expected):
 assert read_domain((value,),[dict(function='gets',capacity_bytes=100)]) is expected

def test_original_c_read_confirms_trailing_token_is_ignored(tmp_path):
 source=tmp_path/'read.c';source.write_text('#include <stdio.h>\nint main(void){char a[100];if(scanf("%s",a)!=1)return 3;puts(a);return 0;}\n')
 binary=tmp_path/'read';subprocess.run(['gcc',str(source),'-o',str(binary)],check=True,capture_output=True,timeout=30)
 result=subprocess.run([str(binary)],input=b'a '+b'z'*200+b'\n',capture_output=True,timeout=2)
 assert result.returncode==0 and result.stdout==b'a\n'
 assert read_domain(('a '+'z'*200,),[dict(function='scanf',capacity_bytes=100)])

def test_legacy_build_success_must_not_inherit_failed_eligibility():
 from selection import engineering_build_eligible
 assert engineering_build_eligible({'status':'FAILED'}, {'commands':[{'returncode':0},{'returncode':0}],'source_hashes_match':True})
 assert not engineering_build_eligible({'status':'FAILED'}, {'commands':[{'returncode':1}],'source_hashes_match':True})
 assert not engineering_build_eligible({'status':'BUILT'}, {'commands':[{'returncode':0}],'source_hashes_match':False})
