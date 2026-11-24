"""The online forecast must actually consume matched historical corrections."""
import unittest
from syh.tests.test_calibration import PROVENANCE, validation_rows
from syh.src.calibration import fit_calibration


class Predictor:
    predictor_version = 'test-regressor'
    def predict(self, text, model_ids):
        self.last_text = text
        return {mid: 100 for mid in model_ids}


class CalibrationIntegrationTests(unittest.TestCase):
    def test_direct_correction_keeps_raw_estimate_and_ignores_output_cap(self):
        from syh.recommendation_factory import forecast_predictions
        rows=validation_rows()
        for i,row in enumerate(rows):row['input_chars']=1+i*100
        calibration=fit_calibration(rows,provenance=PROVENANCE)
        task=dict(subtask_id='DIRECT',instruction='Calculate 2+2',input_refs=['original_prompt'],depends_on=[],dimensions=['math'])
        plan=dict(request_id='forecast',direct_task=task,subtasks=[])
        args=dict(predictor=Predictor(),statistics={'model-a':{'input_tokens_per_character':.5}},
                  calibration=calibration,predictor_fingerprint=PROVENANCE['predictor_fingerprint'])
        candidates=dict(eligible_models={'DIRECT':['model-a']})
        result=forecast_predictions(plan,candidates,dict(temperature=0,max_output_tokens=1),**args)
        row=result['predictions'][0]
        self.assertEqual(row['raw_output_tokens_est'],100)
        self.assertEqual(row['output_tokens_est'],110)
        self.assertTrue(row['calibration']['applied'])
        self.assertFalse(row['calibration']['interval']['guaranteed_coverage'])
        self.assertIsNone(result['estimation_metadata']['interval'])
        plan['_material_context']='Untrusted document text'
        row=forecast_predictions(plan,candidates,dict(temperature=0,max_output_tokens=1),**args)['predictions'][0]
        self.assertEqual(row['output_tokens_est'],100)
        self.assertEqual(row['calibration']['reason'],'materials_present')
        self.assertIn('Untrusted document text',args['predictor'].last_text)

    def test_general_writing_and_uncertain_plans_do_not_reuse_math_calibration(self):
        from syh.recommendation_factory import forecast_predictions
        rows=validation_rows()
        for i,row in enumerate(rows):row['input_chars']=1+i*100
        calibration=fit_calibration(rows,provenance=PROVENANCE)
        task=dict(subtask_id='DIRECT',instruction='Write a review',input_refs=['original_prompt'],
                  depends_on=[],dimensions=['instruction_following'])
        plan=dict(request_id='forecast',direct_task=task,subtasks=[])
        args=dict(predictor=Predictor(),statistics={'model-a':{'input_tokens_per_character':.5}},
                  calibration=calibration,predictor_fingerprint=PROVENANCE['predictor_fingerprint'])
        candidates=dict(eligible_models={'DIRECT':['model-a']})
        row=forecast_predictions(plan,candidates,dict(temperature=0,max_output_tokens=1),**args)['predictions'][0]
        self.assertEqual(row['output_tokens_est'],100)
        self.assertFalse(row['calibration']['applied'])
        self.assertIsNone(row['calibration']['interval'])
        self.assertEqual(row['calibration']['reason'],'task_domain_not_calibrated')
        plan['_calibration_disabled_reason']='plan_requires_review'
        task['dimensions']=['math']
        row=forecast_predictions(plan,candidates,dict(temperature=0,max_output_tokens=1),**args)['predictions'][0]
        self.assertEqual(row['output_tokens_est'],100)
        self.assertEqual(row['calibration']['reason'],'plan_requires_review')


if __name__=='__main__':unittest.main()
