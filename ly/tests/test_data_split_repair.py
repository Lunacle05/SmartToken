import pandas as pd
from ly.scripts.prepare_data_a_splits import split_data_a_frame, DIMENSIONS

def row(i,g,text,human=False):
    d={'sample_id':f's{i}', 'group_key':g,'conversation_id':None,'normalized_query':text,
       'current_message':text,'context':'', 'source_config':'test', 'label_source':'weak'}
    d.update({k:int(i%2==0) for k in DIMENSIONS})
    return d

def test_group_and_duplicate_prompt_held_in_one_partition():
    pool=pd.DataFrame([row(i,f'c{i//2}',f'text{i//2}') for i in range(40)])
    reviewed=pd.DataFrame([row(i,f'c{i//2}',f'text{i//2}') for i in range(4,24)])
    (tr,va,te),report=split_data_a_frame(pool,reviewed)
    assert len(tr)>0 and len(va)>0 and len(te)>0
    for a,b in ((tr,va),(tr,te),(va,te)):
        assert not (set(a['group_key']) & set(b['group_key']))
        assert not (set(a['normalized_query']) & set(b['normalized_query']))
    assert set(va['label_source'])=={'human_reviewed'}
    assert set(te['label_source'])=={'human_reviewed'}
    assert report['model_training_quality']=='WEAK_AND_REVIEWED; NOT INDEPENDENT_BLIND'
