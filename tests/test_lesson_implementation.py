"""Regression controls for student implementation evidence."""
import json
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import lesson_implementation as imp
import quality


class ImplementationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.program = {'nbformat':4,'cells':[
            dict(id='given', cell_type='code', metadata={}, source='x=1'),
            dict(id='work', cell_type='code', metadata={'tags':['response']}, source='def run(x): return None')]}
        self.a = self.emit('student',self.program)
        self.program['cells'][1]['source'] = 'def run(x): return x'
        self.s = self.emit('solved',self.program)
        self.program['cells'][1]['metadata']['tags'] = ['solution']
        self.t = self.emit('teacher',self.program)
        self.spec = {'tolerance':1e-6,'student':'student','teacher':'teacher','cell':'work'}
        self.plan = {'functions':{'run':self.spec}, 'executions':{'student':['work'],'teacher':'teacher'}}
        cases = []
        for i,k in enumerate(['normal','boundary','changed']):
            v={'y':[i,i+1]}
            cases.append({'kind':k,'input':i,'expected':v,
                          'teacher':{'unmodified':True,'actual':v}, 'solver':{'unmodified':True,'actual':v}})
        self.tests = dict(cases=cases, interface='run',cell='work',
                          teacher_sha256=self.t['sha256'], student_sha256=self.s['sha256'])
        self.replays = dict(student=dict(source=self.a['sha256'],original=self.receipt(self.a),solved_book=self.s,
                                         solved_run=self.receipt(self.s)),
                            teacher=dict(source=self.t['sha256'],original=self.receipt(self.t)))

    def emit(self,p,obj):
        (self.root/p).write_text(json.dumps(obj))
        return dict(file=p,sha256=quality.file_digest(self.root/p))

    def receipt(self,ref):
        book=json.loads((self.root/ref['file']).read_text())
        return self.emit('log-'+ref['file'],dict(sha256=ref['sha256'],after_sha=ref['sha256'],result='executed',
                                                 cells={c['id']:{'ok':True,'source_sha':hashlib.sha256(c['source'].encode()).hexdigest()} for c in book['cells']}))

    def verify(self):
        data = dict(reports=self.replays,plan_digest=imp.digest(self.plan),tests={'run':self.emit('tests',self.tests)})
        return imp.inspect(self.root,self.plan,self.root,data)['status']

    def test_discrete_fields_cannot_use_relative_tolerance(self):
        self.assertFalse(imp.equal(1_500_000,1_499_999,1e-6))
        self.assertFalse(imp.equal(1,1.0000001,1e-6))
        self.assertTrue(imp.equal(0.4,0.4000001,1e-6))

    def test_response_needs_work(self):
        for s in ['# done', 'pass', 'def a(): return None', 'def b(): ...', 'x = (']:
            self.assertFalse(imp.substantive({'source':s}),s)
        self.assertTrue(imp.substantive({'source':'def f(d): return [x+1 for x in d]'}))

    def test_paired_inputs_and_wrong_relation(self):
        self.spec['paired']=True
        self.assertEqual(self.verify(),'blocked')
        cases=self.tests['cases']
        cases[1]['differs_from']=0
        cases.append(dict(cases[0],input=5,same_as=0))
        self.assertEqual(self.verify(),'consistent_recorded_implementations')
        cases[3]['same_as']=1
        self.assertEqual(self.verify(),'blocked')
        cases[3]['same_as']=3
        self.assertEqual(self.verify(),'blocked')

    def test_solved_copy_cannot_add_output(self):
        prog=json.loads((self.root/'solved').read_text())
        prog['cells'][-1]['outputs']=[{'text':'secret'}]
        r=self.replays['student']
        r['solved_book']=self.emit('solved',prog)
        r['solved_run']=self.receipt(r['solved_book'])
        self.tests['student_sha256']=r['solved_book']['sha256']
        self.assertEqual(self.verify(),'blocked')

    def test_complete(self):
        self.assertEqual(self.verify(),'consistent_recorded_implementations')

    def test_blank_execution_does_not_count_as_a_solution(self):
        r = self.replays['student']
        r.update(solved_book=self.a,solved_run=r['original'])
        self.tests['student_sha256'] = self.a['sha256']
        self.assertEqual(self.verify(),'blocked')

    def test_empty_or_repeated_samples(self):
        self.tests['cases'][0]['input']=1
        self.assertEqual(self.verify(),'blocked')
        self.tests['cases'].clear()
        self.assertEqual(self.verify(),'blocked')

    def test_wrong_answer_with_right_total(self):
        self.tests['cases'][1]['solver']['actual']={'y':[2,1]}
        self.assertEqual(self.verify(),'blocked')

    def test_mutated_input(self):
        self.tests['cases'][0]['teacher']['unmodified']=False
        self.assertEqual(self.verify(),'blocked')

    def test_corrupted_receipt(self):
        (self.root/'log-student').write_text('{}')
        with self.assertRaises(ValueError):
            self.verify()

    def test_source_and_tolerance(self):
        self.assertFalse(imp.equal([True],[1],1e-6))
        self.assertTrue(imp.equal(0.,1e-8,1e-6))
        self.assertFalse(imp.equal({'y':1},{'z':1},1e-6))
        self.tests['teacher_sha256']='0'*64
        self.assertEqual(self.verify(),'blocked')
        self.spec['tolerance']=100
        with self.assertRaises(ValueError):
            self.verify()

    def test_bound_cell_source(self):
        run=self.replays['student']['solved_run']
        data=json.loads((self.root/run['file']).read_text())
        data['cells']['work']['source_sha']='0'*64
        self.replays['student']['solved_run']=self.emit('stale',data)
        self.assertEqual(self.verify(),'blocked')

    def test_unrelated_work_or_altered_book(self):
        for s in ['def other(x):return x','def run(x): return None\nprint(123)',
                  'def run(x):return x\ndef run(x):return x','def run(x):return x']:
            program=json.loads((self.root/'solved').read_text())
            program['cells'][-1]['source']=s
            if s=='def run(x):return x':
                program['metadata']={'kernelspec':{'name':'changed'}}
            r=self.replays['student']
            r['solved_book']=self.emit('alternative',program)
            r['solved_run']=self.receipt(r['solved_book'])
            self.tests['student_sha256']=r['solved_book']['sha256']
            self.assertEqual(self.verify(),'blocked')
