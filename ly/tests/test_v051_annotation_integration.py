"""V0.5.1 source provenance, label masking, train/test segregation and backend gates."""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from ly.src.task_decomposer.v051_annotation_pipeline import (
    LABELS,RARE_DIMS,merge_sample_proposals,prepare_v051,write_csv,
)
from ly.scripts.check_v051_integration import verify
from ly.scripts.evaluate_v051_four_backends import preflight_inputs

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'ly/data/annotations/v051'


def source(sid, text, split='train', group=None, **dims):
    result={'sample_id':sid, 'current_message':text,'context':'','origin_split':split,
            'source_config':'custom','group_key':group or sid,'conversation_id':'',
            'label_source':'weak_rule'}
    for d in LABELS:
        result[d]=dims.get(d,0)
    return result


def proposal(src,target,suggested):
    row={'sample_id':src['sample_id'],'current_message':src['current_message'],
         'context':src['context'],'origin_split':src['origin_split'],
         'group_id':src['group_key'],'source_config':src['source_config'],
         'target_dimension':target,'proposed_target_label':suggested,
         'original_target_label':str(src[target]),'label_source':'weak_rule',
         'suggestion_status':'AI_POLICY_POSITIVE_REVIEW_REQUIRED',
         'adjudication_status':'PENDING_LY_YJR'}
    row.update({'original_'+d:str(src[d]) for d in LABELS})
    return row


def fixture_dir(tmp_path,rows):
    folder=tmp_path/'rare'
    folder.mkdir()
    for target,index in (('multilingual','01'),('multimodal','02'),('agents','03')):
        r=rows[target]
        assert r
        write_csv(folder / f'{index}_{target}_ALL_pool_review_candidates.csv',r,list(r[0]))
    return folder


def test_reference_corpus_and_integrated_manifest_are_in_sync():
    data=verify(SRC)
    assert data['gate']=='PASS_DATA_STAGING_ONLY'
    assert data['annotated_pairs']==2927
    assert data['unique_prompt_records']==2924
    assert data['shadow_label_specific_training_rows']==6356
    assert data['gold_certified'] is False
    assert data['model_inference_evaluated'] is False


def test_provisional_compare_never_looks_like_independent_gold():
    folder=SRC/'diagnostic'
    status=preflight_inputs(folder/'01_four_backend_inputs_124_diagnostic.csv',
                            folder/'02_provisional_reference_labels_124_NOT_GOLD.csv')
    assert status['rows']==124
    assert status['positive_support']['agents']==0
    assert status['has_agents_positive'] is False
    assert 'NOT_BLIND' in status['gold_status']


def test_new_policy_suggestions_do_not_zero_out_other_dimensions(tmp_path):
    # An old BFCL row originally had agents=1,math=1. Correcting agents=0
    # must NOT convert math or any other dimension to zero or assume Gold.
    a=source('a','Calculate a triangle area',agents=1,math=1)
    m=source('m','Translate this into Spanish',multilingual=0)
    v=source('v','Describe image x',split='test',multimodal=1)
    n=source('n','Write a book review',agents=0,math=0)
    train=[a,m,n,v]
    stage={'agents':[proposal(a,'agents','0')],
           'multilingual':[proposal(m,'multilingual','1')],
           'multimodal':[proposal(v,'multimodal','1')]}
    src=fixture_dir(tmp_path,stage)
    report=prepare_v051(src,train,[],tmp_path/'out')
    assert report['proposals']==3
    with (tmp_path/'out/v051_shadow_train_agents.csv').open(encoding='utf-8-sig') as f:
        records=list(csv.DictReader(f))
    corrected=next(r for r in records if r['sample_id']=='a')
    assert corrected['label']=='0'
    assert corrected['label_mask']=='agents'
    assert 'math' not in corrected  # no false eight-label matrix emitted
    assert corrected['not_gold']=='1'
    assert a['math']==1  # immutable original data preserved
    assert report['not_eligible_for_shadow_training']==1  # original TEST excluded
    with (tmp_path/'out/v051_shadow_train_multimodal.csv').open(encoding='utf-8-sig') as f:
        records=list(csv.DictReader(f))
    assert not any(r['sample_id']=='v' for r in records)


def test_valid_group_leak_protection_and_uncertain_label_exclusion(tmp_path):
    first=source('one','translate to German',group='same-group')
    heldout=source('other','different question',split='valid',group='same-group')
    uncertain=source('uncertain','please book a trip',agents=1)
    separate=source('separate','Generate an image',multimodal=1)
    stage={'multilingual':[proposal(first,'multilingual','1')],
           'multimodal':[proposal(separate,'multimodal','1')],
           'agents':[proposal(uncertain,'agents','')]}
    report=prepare_v051(fixture_dir(tmp_path,stage),
                        [first,heldout,uncertain,separate],[],tmp_path/'out')
    assert report['not_eligible_for_shadow_training']>=2
    ml=next(csv.DictReader((tmp_path/'out/v051_shadow_train_multilingual.csv').open(encoding='utf-8-sig')),
            None)
    assert ml is None or ml['sample_id']!='one'
    agents=list(csv.DictReader((tmp_path/'out/v051_shadow_train_agents.csv').open(encoding='utf-8-sig')))
    assert not any(r['sample_id']=='uncertain' for r in agents)


def test_tampered_original_prompt_is_rejected(tmp_path):
    a=source('a','Translate to Italian',multilingual=1)
    mm=source('mm','see this diagram',multimodal=1)
    ag=source('ag','call the API now',agents=1)
    stage={'multilingual':[proposal(a,'multilingual','1')],
           'multimodal':[proposal(mm,'multimodal','1')],
           'agents':[proposal(ag,'agents','1')]}
    stage['multilingual'][0]['current_message']='MODIFIED CONTENT'
    with pytest.raises(ValueError,match='current_message changed'):
        prepare_v051(fixture_dir(tmp_path,stage),[a,mm,ag],[],tmp_path/'out')


def test_same_sample_multidimension_does_not_get_duplicated():
    r=source('x','Make a diagram and explain in Spanish',multilingual=0,multimodal=1)
    merged=merge_sample_proposals([proposal(r,'multilingual','1'),
                                   proposal(r,'multimodal','1')])
    assert len(merged)==1
    assert merged['x']['suggested_targets']=={'multilingual':'1','multimodal':'1'}
    assert merged['x']['original_labels']['multilingual']=='0'
    assert merged['x']['original_labels']['multimodal']=='1'
