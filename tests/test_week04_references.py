"""Validity and boundary checks for independent numeric references used by the Week 4 audit."""
from pathlib import Path
import unittest,sys,copy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import quality as q

def oracles():
    return {
        'scope_and_evidence':dict(kind='binary_metrics',tp=0,fp=0,fn=2,tn=2,zero_division=0,
                               expected=dict(accuracy=0.5,precision=0,recall=0,f1=0)),
        'known_labels_and_new_groups':dict(kind='channel_rule',training=[[1,2,-1],[2,3,-1],[3,1,-1],[5,7,1],[7,6,1],[8,5,1],[9,0,0]],validation=[[3,7],[2,5],[3,8],[8,8],[1,2],[6,7]],truth=[1,-1,-1,1,-1,1],expected=[[4,-1,5,1,0],[4,-1,4,0,2]]),
        'same_validation_evidence':dict(kind='input_ceiling',readings=[2,4,6,None,2,4,4,6],y=[-1,-1,1,1,-1,1,-1,1],expected=[6,7]),
        'score_probability_action':dict(kind='logistic_loss',z=[0,1],y=[1,-1],threshold=0.5,expected=[[.5,1,.6931471805599453],[.7310585786300049,1,1.3132616875182228]]),
        'neighbor_geometry_and_vote':dict(kind='distance_vote',X=[[-1,0],[1,0],[0,2],[0,-3]],ids=[8,2,5,3],y=[1,-1,1,-1],query=[0,0],k=2,expected=[[2,8],-1]),
        'tree_split_and_path':dict(kind='gini_threshold',x=[1,2,3,4,5,6],y=[1,-1,1,-1,-1,-1],cuts=[1,3],expected=[3,2/9]),
        'ensemble_comparison':dict(kind='probability_vote',p=[[.60,.75],[.55,.50],[.05,.25]],expected=[[.4,-1,1],[.5,-1,-1]]),
        'margin_and_kernel':dict(kind='linear_margin',X=[[.5,1],[1,0],[0,1]],w=[3,4],b=-5,y=[1,1,-1],expected=[[.5,.1,.1,.5],[-2,-.4,-.4,3],[-1,-.2,.2,0]]),
        'folds_and_information_time':dict(kind='fold_means',groups=list('AABBGGHH'),readings=[2,4,6,None,2,4,4,6],held_out=[['B','H'],['A','G']],expected=[[3,[6,3,4,6]],[16/3,[2,4,2,4]]]),
        'search_freeze_and_test':dict(kind='select_candidate',ks=[1,2,3],scores=[[.25,.75],[.25,.75],[.25,.25]],train_sizes=[4,4],expected=[1,.5,7]),
        'matching_and_output_unit':dict(kind='eligible_query',ids=[72,34,8,51],views=list('ABBA'),X=[[1,1],[1,3],[3,1],[4,2]],query=[1,1],view='A',expected=8),
        'public_transfer_and_independent_choice':dict(kind='cost_comparison',n=72,errors=[[37,1],[0,2]],costs=[1,50],expected=[[34,87],[70,100]])
    }

class ClassificationReferences(unittest.TestCase):
    def test_annotated_zero_and_exact_cut(self):
        spec = oracles()['known_labels_and_new_groups']
        spec.update(validation=[[4, 4]], truth=[-1])
        base = q.classification_reference(spec)
        self.assertEqual(base, [[4, -1, 1, 0, 0], [4, -1, 1, 0, 0]])
        spec['training'].append([4, 0, -1])
        self.assertEqual(q.classification_reference(spec),
                         [[4.5, -1, 1, 0, 0], [4, -1, 1, 0, 0]])
        spec['training'] = [r for r in spec['training'] if 0 not in r]
        self.assertEqual(q.classification_reference(spec), base)

    def test_repeated_coordinates_change_the_neighbor_at_five(self):
        spec = oracles()['neighbor_geometry_and_vote']
        for k, winner, label in [(1, 2, -1), (4, 2, -1), (5, 5, 1)]:
            for scale in [0.25, 1, 3]:
                sample = dict(spec, k=1, query=[0] * (k + 1),
                              X=[[scale*a]*k + [scale*b] for a, b in spec['X']])
                self.assertEqual(q.classification_reference(sample), [[winner], label])

    def test_all_numbers_and_nonunique_controls(self):
        self.assertEqual(q.WEEK4_ORACLES,{r['kind'] for r in oracles().values()}-{'binary_metrics'})
        for name,s in oracles().items():
            with self.subTest(objective=name):
                actual=q.oracle(s)
                self.assertTrue(q._same(actual,s['expected']))
                bad=copy.deepcopy(s)
                bad['expected']=float('inf')
                self.assertFalse(q._same(q.oracle(bad),bad['expected']))

    def test_known_label_and_feature_permutation(self):
        p=oracles()['known_labels_and_new_groups']
        c=q.oracle(p)
        p['training']=[p['training'][-1]]*4+p['training'][:-1]
        self.assertEqual(q.oracle(p),c)
        p['training']=[[b,a,y] for a,b,y in p['training']]
        p['validation']=[[b,a] for a,b in p['validation']]
        self.assertEqual(q.oracle(p),c[::-1])

    def test_ties_and_repeated_readings(self):
        self.assertEqual(q.oracle(dict(kind='input_ceiling',readings=[1,None,1],y=[1,-1,1])),[2,3])
        self.assertEqual(q.oracle(dict(kind='input_ceiling',readings=[1,1,1],y=[1,-1,1])),[2,2])
        p=dict(kind='distance_vote',X=[[0],[0]],ids=[19,2],y=[1,-1],query=[0],k=1)
        self.assertEqual(q.oracle(p),[[2],-1])
        self.assertEqual(q.oracle(dict(p,k=2)),[[2,19],-1])
        self.assertEqual(q.oracle(dict(kind='gini_threshold',x=[0,1,2],y=[1,-1,1],cuts=[1,0])),[0,1/3])
        self.assertEqual(q.oracle(dict(kind='probability_vote',p=[[.8],[.2]])),[[.5,-1,-1]])

    def test_margins_loss_and_equalities(self):
        s=dict(kind='linear_margin',X=[[1,0],[0,1]],w=[1,0],b=-1,y=[1,1])
        self.assertTrue(q._same(q.oracle(s),[[0,0,0,1],[-1,-1,-1,2]]))
        s.update(w=[2,0],b=-2)
        self.assertTrue(q._same(q.oracle(s),[[0,0,0,1],[-2,-1,-1,3]]))
        self.assertEqual(q.oracle(dict(kind='logistic_loss',z=[1000,-1000],y=[-1,1],threshold=.5)),[[1,1,1000],[0,-1,1000]])

    def test_fold_omission_and_refit_count(self):
        s=dict(kind='fold_means',groups=['P','Q','Q','P'],readings=[None,0,None,9],held_out=[['Q'],['P']])
        self.assertEqual(q.oracle(s),[[9,[0,9]],[0,[0,9]]])
        p=dict(kind='select_candidate',ks=[3,1],scores=[[.6,.7],[.4,.9]],train_sizes=[4,5])
        self.assertEqual(q.oracle(p),[1,.65,5])
        p.update(scores=[[1,.7],[.4,.9]])
        self.assertEqual(q.oracle(p),[3,.85,5])

    def test_gallery_control_and_change(self):
        a=oracles()['matching_and_output_unit']
        for key in ['X','views','ids']:a[key].reverse()
        self.assertEqual(q.oracle(a),8)
        a['weights']=[2,1]
        self.assertEqual(q.oracle(a),34)
        a['views']=['A','B','A','A']
        self.assertEqual(q.oracle(a),8)

    def test_cost_reversal(self):
        p=oracles()['public_transfer_and_independent_choice']
        self.assertEqual(q.oracle(dict(p,costs=[1,1])),[[34,38],[70,2]])
        self.assertEqual(q.oracle(p),[[34,87],[70,100]])

    def test_bad_contracts_rejected(self):
        faults=[dict(training=[[1,2,0]]),dict(readings=[None]*8),dict(threshold=1.2),dict(k=0),
                dict(cuts=[6]),dict(p=[[.5,.1],[.9]]),dict(w=[0,0]),dict(held_out=[['A'],['B']]),
                dict(train_sizes=[2,4]),dict(views=list('AAAA')),dict(costs=[-1,1])]
        for s,fault in zip(list(oracles().values())[1:],faults,strict=True):
            with self.subTest(kind=s['kind']):
                with self.assertRaises(ValueError):q.oracle(dict(s,**fault))
if __name__=='__main__':unittest.main()
