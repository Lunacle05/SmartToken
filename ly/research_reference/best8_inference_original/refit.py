"""Refit research head bank from original 3037 development rows and frozen V14 choices.

This reconstructs the final-fit recipe using V19 verified cached embeddings.
It does NOT reproduce the original 5-fold nested-CV evaluation nor its 5 OOF F1s,
and results may vary across scikit-learn versions. Never overwrite originals.
"""
from __future__ import annotations
import json
from pathlib import Path

import numpy as np
import joblib
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from .constants import LABELS
from .data import load_development


def refit_v14(artifact_dir, output_file):
    artifact_dir=Path(artifact_dir)
    data=load_development(artifact_dir)
    choices=json.loads((artifact_dir/'exp0102_final_fit_choices.json').read_text(encoding='utf-8'))['final_choices']
    texts=data['texts'];E=data['E'];Y=data['y']
    w=TfidfVectorizer(analyzer='word',ngram_range=(1,2),max_features=25000,
                      min_df=2,sublinear_tf=True,strip_accents='unicode')
    c=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),max_features=35000,
                      min_df=2,sublinear_tf=True)
    lex=sparse.hstack([w.fit_transform(texts),c.fit_transform(texts)],format='csr')
    em=sparse.csr_matrix(np.asarray(E,dtype=np.float64))
    early=sparse.hstack([lex,2.0*em],format='csr')
    heads={}
    for j,label in enumerate(LABELS):
        chosen=choices[label]
        fam=chosen['family'];config=chosen['config']
        def train(x):
            return LogisticRegression(C=float(config['C']),class_weight=config['class_weight'],
                solver='liblinear',max_iter=500,random_state=20261110).fit(x,Y[:,j])
        if fam=='F0_EMBED_LR':estimators={'emb':train(em)}
        elif fam=='F1_EARLY_LR':estimators={'early':train(early)}
        elif fam=='F2_LATE_FUSION':estimators={'emb':train(em),'lex':train(lex)}
        else:raise ValueError(f'Unknown V14 family {fam}')
        heads[label]={'family':fam,'estimators':estimators,'alpha':float(chosen['alpha']),
                      'threshold':float(chosen['threshold']),'inner_choice':chosen}
    ref=data['registry']
    bundle={
      'version':'LY_V14_REFIT_CACHED_3037_INTEGRATION_EXPERIMENT',
      'labels':list(LABELS),
      'source_dataset':'V19_VERIFIED_3831_DEV3037',
      'production_ready':False,
      'fast_tokenizer_parity_verified':False,
      'encoder':ref['shared_encoder'],
      'text_mode':'CURRENT_USER_PROMPT_ONLY',
      'max_length':128,
      'embedding_scale':2.0,
      'data_hashes':ref['data_provenance'],
      'frozen_encoder_training_exposure_unknown':True,
      'oof_scoped_to':'NOT_EVALUATED_REFIT_ONLY',
      'word_vectorizer':w,'char_vectorizer':c,'heads':heads,
      'training_rows':3037,'historical_test_used_for_fit':False,
    }
    output_file=Path(output_file)
    output_file.parent.mkdir(parents=True,exist_ok=True)
    joblib.dump(bundle,output_file,compress=3)
    return {'status':'REFIT_FROM_FROZEN_DEV_ONLY_NO_NEW_F1','model_path':str(output_file),
            'train_rows':3037,'research_only':True,
            'caution':'Unverified tokenizer parity; OOF F1 belongs to original out-of-fold predictions, not this refit.'}
