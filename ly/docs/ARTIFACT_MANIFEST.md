> **历史快照（2026-11-05）**：本文件原样保留历史 SHA 追踪，不是 2026-11-16 最新缺失文件清单。最新资产与修复结果请看 [`REPAIR_20261116.md`](REPAIR_20261116.md)、`ly/FILE_MANIFEST.csv` 与 `ly/DELIVERY_MANIFEST.json`。

# LY Artifact Manifest

Date: 2026-11-05  
Branch: `codex/ly-production-ready-v1`

---

## 1. Purpose

This manifest identifies the baseline artifacts that must stay traceable while LY moves from demo-ready to production-ready. Large files are intentionally excluded from Git; this manifest records their identity and SHA256.

---

## 2. Baseline artifacts

| Artifact | Path | SHA256 |
|---|---|---|
| Eight-dimension classifier | `ly/data/models/task_classifier/logreg/model_bundle.joblib` | `C927270338B814D19288294CF9F808E184626EC9F38B315EE20D80D156D6B8E3` |
| Structural should_split model | `ly/data/models/dataB_600/structural_should_split_bundle.joblib` | `6CD2859302D7045DBFD8FA16F47B1F987425EE963B2F83F6C647D61EFE13918F` |
| Legacy boundary model | `ly/data/models/dataB_600/boundary_bundle.joblib` | `0BD33AE8A270192242ED460655ED776BE82E63AFCBC424BBB4830580C13742E1` |
| Gold-independent boundary model | `ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib` | `F239E94222F4402EF32F146953C440BA107E58EE71828B3927C3AE5EC146AE8E` |
| Data A pooled dataset | `ly/data/processed/dataA_pooled.parquet` | `CA47C0B54090D0E89F71377333556E21779A12F6DDFF9D1DAA3DDC78885A88F9` |
| Data B 600 dataset | `ly/data/annotations/dataB_600.csv` | `D55469D76997A4418300DA25C22E8458EEACC4EE471F5FA351E1FA325757190A` |
| Data B 80 gold dataset | `ly/data/annotations/dataB_gold_80.csv` | `04E1B7C71869A9E69164D2B087BD2274A3013FF54373369174CC7979A070C4E7` |
| Independent gold review worklist | `ly/data/eval/gold_independent/gold_review_100.csv` | `EA3CA44334052404C07C78F22FD6C9A15BCCDBD0CD6B18BAD35C6351044E13F1` |
| Independent gold review stats | `ly/data/eval/gold_independent/gold_review_100_stats.json` | `3D7D24742A8A6B251B3F49797A3B81798ED0AB9A050E27BCBB6AB6712CA41D11` |
| Independent gold v1 CSV | `ly/data/eval/gold_independent/gold_independent_v1.csv` | `EA3CA44334052404C07C78F22FD6C9A15BCCDBD0CD6B18BAD35C6351044E13F1` |
| Independent gold cases JSONL | `ly/data/eval/gold_independent/cases.jsonl` | `01DF66E38CF8D8AAF201A88A93EC4BD21B90F800DF0825CCC193274227C27086` |
| Independent gold labels CSV | `ly/data/eval/gold_independent/labels.csv` | `E9184ED1CB9ABA276FDC87371E602F735A8F1BE110454E0734293698DFD09AE1` |
| Independent gold v1 stats | `ly/data/eval/gold_independent/gold_independent_v1_stats.json` | `28E0E224F43DB2AA8594066D46DE900031E62AEF4C54B4550D9A775600311C10` |
| Independent gold leak check | `ly/data/eval/gold_independent/leak_check.json` | `274BFF0F7453FE920F2EC2A2BA4E7E895F5737D4B97ACB44338FAD8AA9AB9796` |
| Independent gold v1 manifest | `ly/data/eval/gold_independent/manifest_v1.json` | `AC530148257084DC2340FEA3915338971098C7E830DBDDAB3750CB2F6CA54F4A` |
| Gold should-split metrics | `ly/experiments/gold_test_v1/should_split_metrics.json` | `11C084B3EAA6C7477AE4C38AFE1AF601B2ED7D2037768B316ED15D3003007D85` |
| Gold boundary metrics | `ly/experiments/gold_test_v1/boundary_metrics.json` | `2727B8CBD67FEA17B3A053C70A55366796EF5A2CAAB16A43FCC010B3AD379981` |
| Gold-independent boundary training report | `ly/experiments/gold_test_v1/boundary_gold_independent_training.json` | `B3F5AFFD53AE7D37CC61F91E9290C2A8CBB458181CE0AE1AECFBAE795F29BA12` |
| Gold task-classifier metrics | `ly/experiments/gold_test_v1/task_classifier_metrics.json` | `4EC67BB08DB02B8A272A198D735B6D3C7E36206CF69195AC1EABD63AFDD8DB66` |
| Gold evaluation summary | `ly/experiments/gold_test_v1/summary.json` | `26B31A4B92180D78FC6C43F5D796E4A5AB60969F148385D2543F654A7989B0C4` |
| Gold error analysis | `ly/experiments/gold_test_v1/ERROR_ANALYSIS.md` | `72A0DD18D444C45CD8769633F9E0961221AA49E0AD48EB28FA850B3A900D0183` |
| Phase 1 execution report | `docs/LY_Production_Ready_Phase1_Execution_Report.md` | `6D7A52405FF494A2A88EFB7605653528FDF154D5B92F918269E41476749D7B66` |
| Phase 1 smoke TaskPlan | `ly/experiments/gold_test_v1/smoke_task_plan.json` | `806E06A001B8F4127B25A8A2F4C81714AB3F5B73E8E733B1F53359E57D3814BD` |
| Final Sentence Transformer classifier | `ly/data/models/task_classifier/sentence_transformer_remediation_final_v1/model_bundle.joblib` | `BCAA9270551CA0E264EE11026FC7C7AB9C61CE458B7B2E98A0E01C95E5100131` |
| Final classifier metrics | `ly/data/models/task_classifier/sentence_transformer_remediation_final_v1/metrics.json` | `980309A055909B2ABD2996DD050ECBED75FB0394921B2985CFE1B63BD7DEEA36` |
| Final classifier test predictions | `ly/data/models/task_classifier/sentence_transformer_remediation_final_v1/test_predictions.parquet` | `BB1FABBD9EB55E8A9D3E53097979719997DEBECE7EBA0126BCA441A08D9BFDA4` |
| Local embedding weights | `ly/data/models/task_classifier/sentence_transformer_remediation_final_v1/embedding_model/model.safetensors` | `7A77D5DA5EE721C7C740E4082447D3026B6521D3EAC5EDB93EDB6AA88F03B7D7` |
| Local embedding tokenizer | `ly/data/models/task_classifier/sentence_transformer_remediation_final_v1/embedding_model/tokenizer.json` | `6040BA36E3E2F7B2FA6AE076B69D024A08666BEA4C345105A32E542900FCC7E7` |
| Active-learning worklist | `ly/data/active_learning/active_learning_worklist_v1.csv` | `C6265204387D7254FC2D45D97DC481231BEF2846239D2124FABF674AAEAF8D13` |
| Active-learning stats | `ly/data/active_learning/active_learning_worklist_v1.stats.json` | `F88693ED38B012F77D6C63E44DAD0F0752E6DA483BF7E5A0932A0271FB850759` |
| Prefilled active-learning CSV | `ly/data/active_learning/active_learning_worklist_v1_prefilled.csv` | `336F65E866B8216F024040C8EF6BE74ED52F4C714E0A4BE1C33A3725C794A397` |
| Prefilled active-learning Excel | `ly/data/active_learning/active_learning_worklist_v1_prefilled.xlsx` | `A303B4FB9ADFC78298053E78B3ABEED02AD966999DDC779447FC03C10745AEF4` |
| Prefill stats | `ly/data/active_learning/active_learning_worklist_v1_prefilled.prefill_stats.json` | `76A53CA77B9350A6EBCF152D7ADE2080D3B47E1E0A4675EA77833A9B498629BF` |
| Active-learning gold CSV | `ly/data/active_learning/gold_v1/active_learning_gold_250.csv` | `7D5EF4783CB3BB1BB089D205062F1426119E3C8E6D2B6DE20CD2DFC7978C1406` |
| Active-learning gold parquet | `ly/data/active_learning/gold_v1/active_learning_gold_250.parquet` | `5C2C66CCDB454331BFF7D0520A245F44DD9AB2F079F75337D78223E6D1305573` |
| Active-learning gold stats | `ly/data/active_learning/gold_v1/active_learning_gold_250_stats.json` | `9C6CE64E3E9C8EE9A8B361BD75C819788A4A5AB82F1E39D6E467E0C2AC8C69FA` |
| Active-learning gold manifest | `ly/data/active_learning/gold_v1/manifest.json` | `E835D7B1512692A1493565D8998137EAFC8ABB691AEF85C1B395CCD88AB2D3A1` |
| Active-learning selection script | `ly/scripts/select_active_learning_samples.py` | `1D168ABB22E1EA9BB0ED7BF7D137755FAF342295D0C7CFE70ED6021302CE0019` |
| Active-learning prefill script | `ly/scripts/prefill_active_learning_worklist.py` | `62D5E722E18EC8B2E2901C7900017313252A60BBE29284D887F05BD2E228CE86` |
| Active-learning v2 worklist | `ly/data/active_learning/active_learning_worklist_v2.csv` | `7F1BC12E10137D7CF6349D76E6C5106D2D0A5E9A79FFCB081895B74CFD7EDF06` |
| Active-learning v2 stats | `ly/data/active_learning/active_learning_worklist_v2.stats.json` | `2A21697444F28E7E104B9195F611870DD70B76EF37B1DDB93E6052D6EBD82C3D` |
| Active-learning v2 prefilled CSV | `ly/data/active_learning/active_learning_worklist_v2_prefilled.csv` | `BA2D11CD81CC206287BC2BFE53A3E4690C265010EAA2E4BE758C7304332934BE` |
| Active-learning v2 prefilled Excel | `ly/data/active_learning/active_learning_worklist_v2_prefilled.xlsx` | `C1EA01D1F707ECFC35B29C1568717809628ABE52734E2AD44A204D8DA45EBC3B` |
| Active-learning v2 prefill stats | `ly/data/active_learning/active_learning_worklist_v2_prefilled.prefill_stats.json` | `6245DA403B586ADB90741A19689A82CA6F72E70EBB6DB986A04A113B72BD9EE3` |
| Active-learning gold v2 CSV | `ly/data/active_learning/gold_v2/active_learning_gold_250.csv` | `FE5B9279F9190A95D5E4D8AC5597FA950CA739261523FA5994B9AFD91BFD4566` |
| Active-learning gold v2 parquet | `ly/data/active_learning/gold_v2/active_learning_gold_250.parquet` | `7D3497E6BC030BC686C75272B6E90334CC237AFDD3E296EE03DDF1056C02399B` |
| Active-learning gold v2 stats | `ly/data/active_learning/gold_v2/active_learning_gold_250_stats.json` | `E0094B5EDEAF7C59FB61AA56EA6A48CA1C3EBB49256F96D1A90A6C5059665D2E` |
| Active-learning gold v2 manifest | `ly/data/active_learning/gold_v2/manifest.json` | `F0036BE1D2B674F465429084BAA838A764412AE34BEFC6B48B4F0934039F8CD9` |
| YJR update report | `docs/YJR_Update_2026-11-06.md` | `752D6D28993275657161998E2077A2DDF932F091B1985DEFE9C2E2B8FEFD21FF` |
| YJR real models | `yjr/configs/models.json` | `6391FA207C28A94D0342ED51EBC6A260B3DFA3F4C7AFAD81E13EDA7973C9948D` |
| YJR model sources | `yjr/configs/model_sources.json` | `092F5FB0C2EE128971637D28C17D476ADF43B160DD576F12CD0BC3CC9C713F13` |
| YJR quality policy | `yjr/configs/quality_policy.json` | `80CDFA9894C05DBBE42D829730C77EF86AF1952CCD068111619BC9A5D7CFA39A` |
| YJR LMSpeed snapshot | `yjr/data/catalog/lmspeed.snapshot.json` | `425EF909CEECCA000D020025D07D30FDA88790A1809DD741437CAD289DE53728` |
| YJR real catalog verifier | `yjr/verify_real_catalog.py` | `276F079F692D5CB409A5AED6964ECDB53C885A50E95570BBE90CBBA52A31C141` |
| YJR RealCatalog | `yjr/src/model_catalog/real_catalog.py` | `C4BBC9F45053C084038FA918EBD8C4DC9634E2EB8A231DDA043FCCBABF7ED6CE` |
| Active-learning v2 IF-only model | `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/model_bundle.joblib` | `C982D37EA5676534A18164EFDDB4C088F2992A9EF9CC113B9FAB0BFFE93AED7F` |
| Active-learning v2 IF-only metrics | `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/metrics.json` | `503C9D53B7CC99C4CD8A61AA8B133A40B7DD3B0706D70260B5F1DA2DE80D93DD` |
| Active-learning v2 IF-only predictions | `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/test_predictions.parquet` | `95FB0C9F45340B5AF4BDFD3AF261D16FF5E7CC8F83411B4FFBA3D63CF587C267` |
| LLC missing-deliverable interfaces | `integration/llc_interfaces.py` | `D7A1D556A3D2658AD78782EF1FF9E2A5FA44612DB0E2A8B371AA6B338056CEF9` |
| LLC missing-deliverable checklist | `docs/LY_Part2_LLC_Missing_Deliverables.md` | `A275928AAA8EF503D8C022A2AC6DD46635F8763A2B0063D864231828D9334B24` |
| Service metrics collector | `ly/scripts/collect_service_metrics.py` | `958977369AC949D97592953937D96759BB9373CA5850A813CB8C212A2BA50F01` |
| Hardening test metrics | `ly/logs/hardening_test_metrics.json` | `F3DE72D351D779AAD8375D812492ABDE1B743C4DB0BFC73805739A15A0CA27FA` |
| Real Prompt audit protocol | `ly/docs/Real_Prompt_Audit_Protocol.md` | `685ED1B2FD1EA799A6C2487F8146D50B97E01F07AE9045210B87A792631D005C` |
| Real traffic intake schema | `ly/docs/Real_Traffic_Intake_Schema.md` | `A2E27E98B283B3BB39D2A5B4AD2CEE10BFBD93E1A3E215E238B0EA20B90345BB` |
| Real prompts workspace README | `ly/data/real_prompts/README.md` | `1DF1A23CE41073318220BC5A2FCB681F940C29D78C03B2F42332E097BB4F3CD1` |
| Real prompts template | `ly/data/real_prompts/template.csv` | `EE32F2CD502D876CADFFC5825193880CDE7693586A37865B01BC816C151F130E` |
| Real traffic collector | `ly/scripts/collect_real_prompts.py` | `677FB4BDF0F4CDEC4E39EC3A2D3D5B62DBC4138F6880BEB9A0351DFC3AD5A58A` |
| Real traffic example input | `ly/data/real_prompts/example.csv` | `69DC2762EEC90B466378DFD482CEC938C970FE46CD36B0620CA0E75E20AB0E4D` |
| Real traffic example output | `ly/data/real_prompts/example.normalized.csv` | `ADC2BA056F0BC4C1BABF75AB26BCD5EFA10307F4E442876382B25C528B2FA5CC` |
| Real traffic example stats | `ly/data/real_prompts/example.stats.json` | `8FDD4710F22103671FF7D99256D70BD1810B26A0C6A399E83703F18450717412` |
| Context and material proposal | `ly/docs/Context_and_Material_Contract_Proposal.md` | `3FB7EF24E7AC5354242AB7B6FF08B42AEA9B90B28C6F9B2D61C922E366B9E3EA` |
| Authorization and timeout policy | `ly/docs/Authorization_and_Timeout_Policy.md` | `51EC4372B7F7B6022FD8DEE0DBB501860163817C41B617BC3BABD1A88C54F7D4` |
| PR curve generator | `ly/scripts/generate_pr_curves.py` | `5ED6D0178C4CA2C5227588C638132BC8D1F0B95A952EC9381B132448647B12E2` |
| Service alert checker | `ly/scripts/check_service_alerts.py` | `049A88CEE4946DED28EA2B93B01307B38DDBBFBD144D76C5BB1F5AB59A6CC94C` |
| Model stage comparison | `docs/Model_Stage_Comparison_v1.md` | `3839958EA59B3E85A78A89A82A9B86E9E3974342ED4592EE6021B65DCC108D32` |
| Version freeze checklist | `docs/Version_Freeze_Checklist.md` | `09259C4CEE807D098B05DE7CF83D0CDA690C0028829F2426ACAFBC0FE34147B1` |
| Gap closure report | `docs/LY_Gap_Closure_2026-11-06.md` | `19CCF787141296515CA94D2A49964369FBBB880730C688D8D0B9DE98FAD7C46A` |
| Sentence Transformer upgrade doc | `ly/docs/Sentence_Transformer_Upgrade.md` | `E923D69FE74A2E4C47E32B08D0996BCDFA96BAE2E11DF1E01964EF3775307D38` |
| Active learning orchestrator | `ly/scripts/active_learning.py` | `F5E2A33EAF889BF656843E7A64A0D667A6A5B2142A524CCAB3EE67AC733A9D06` |
| Passing metrics sample | `ly/logs/sample_metrics_pass.json` | `7F7B05335C4D3A425D3D0B4610362A601BEB083E080CAEA3772DBC6DEC04BD9A` |
| Passing alerts sample | `ly/logs/sample_alerts_pass.json` | `86A487E2990C20071ADAD34A1F937A3A5FB885C778781A20551E8871C902111B` |
| PR curve summary | `ly/experiments/pr_curves_v1/summary.json` | `5223BD332CED1543ACB11F3D08A8CA600D7751A43B98B8014BFB1ADC820F9D0B` |
| Coding PR curve | `ly/experiments/pr_curves_v1/coding.json` | `14D8BDF6717624E7C16C775F30DFD548F2ED328A15CAC860A66868AB26123CD2` |
| Math PR curve | `ly/experiments/pr_curves_v1/math.json` | `4EECC0FC77F238075D21CD41DC7DD297FAEA5C4ABD555403886D655C25F159B0` |
| Reasoning PR curve | `ly/experiments/pr_curves_v1/reasoning.json` | `8758E68F0D78D7F96DEA018663E7328F9479041E2F7DD6937B58F6707C53CDD7` |
| Knowledge PR curve | `ly/experiments/pr_curves_v1/knowledge.json` | `835A677BBE1198FEFCBF625F5B038769F654CE65195B8AFD77D864CE56247A86` |
| Multimodal PR curve | `ly/experiments/pr_curves_v1/multimodal.json` | `411C8E0E75F10A7DA938EF37ED6757F41DB889A417C8EF976AEBA17F267BE3A5` |
| Multilingual PR curve | `ly/experiments/pr_curves_v1/multilingual.json` | `B4A0C3E35396EB14A75C7DF102F60239DF909B9A553C31CB8A9879484AFC197C` |
| Agents PR curve | `ly/experiments/pr_curves_v1/agents.json` | `7B48E616DE971D8CEDC94C903C1DB9AFAF54F07B03DEDA87EC0E908217E9C30B` |
| Instruction-following PR curve | `ly/experiments/pr_curves_v1/instruction_following.json` | `A07DA4C58DD3B76CDC871EAB57756C68467E82A274BFE42A05DD9260EE678F1A` |
| Internal 10 runner with RealCatalog | `integration/team_e2e_internal_10.py` | `5186DF4287095C34A2EA25B635D87B1065C936AC740197E21749A6A49F6192B7` |
| Internal 30 runner with RealCatalog | `integration/team_e2e_internal_30.py` | `3E392134E23060D7B42952A78EAC40182F6543D8E4E328DD394C67C421582D91` |
| Phase 2 report with LLC gaps | `docs/LY_Production_Ready_Phase2_Internal_Integration_Report.md` | `23D9DD961A737D6F085D6A0F518D5A2A597FC595FA05F9E595883B7768B9B945` |
| Operations runbook with monitoring | `docs/OPERATIONS.md` | `F5E3AD68CF9D5E104CBE11B9D52409AF88F40059B90AC2BD9ACA1FDDF2E578A4` |
| SmartToken README with LLC gaps | `README_SmartToken.md` | `DA44F73B787A75B2C2187066311CB4E4379B86F23C3AFD3215C82A3AFC9CC9D4` |
| Active-learning targeted trainer | `ly/scripts/fine_tune_active_learning_estimators.py` | `074A04BD9FE47EDE413FB80914C03B17EF982244F27710CD6C12B6C9B440A59F` |
| Priority execution report | `docs/LY_Priority_Execution_2026-11-06.md` | `E0407D55B191554C892EF11CF4A3A7A1D7E34DE819380997FC0702FF68F8343C` |
| Error-analysis script | `ly/scripts/analyze_task_classifier_errors.py` | `73E984DCA13710746037550136AF47D6EA536CDA1278A0A5EF0C70817BCDA89F` |
| Error-analysis summary | `ly/experiments/error_analysis_v1/summary.json` | `ECF031DBF241E37BC3A8B0832A654CC68FE27E116F39AE99355AC7C24B3791FD` |
| Error-analysis rows | `ly/experiments/error_analysis_v1/all_errors.csv` | `74E0300636434AC27393D3D710E6D3018481DC53E7C4BE87767ED416249EEE8C` |
| Threshold-calibration script | `ly/scripts/calibrate_task_classifier_thresholds.py` | `E6CF19AC98D5F9E9800A8E6C41474D1F7FC2054F35E83F6B764691E1740E984A` |
| Threshold-calibration report | `ly/experiments/threshold_calibration_v1.json` | `0A96A0E939F421B2B995F637D567EAC1CAA026E61BAC3DBB7FD349734E3EAE17` |
| Hardened service script | `ly/scripts/serve.py` | `0154CFB2DBBBF000D53DD04D4303679A42035E654EA72DD6BE4288B9DC3DA932` |
| Hardened e2e Mock script | `ly/scripts/e2e_mock.py` | `C4C3DA6C207BE5B61690A84F07232CD30B76B8EF90BEF2F66910A26F7053BCBA` |
| Service-hardening test | `ly/tests/test_service_hardening.py` | `56DCFE0A88CAFA427C91C7E6EC55B8C90E1B24A6E1D50B154834385327944235` |
| Hardening verification log | `ly/logs/hardening_test.jsonl` | `C62AF36E85DA6AF8271BE961E9E758C7CE34E7D63B93D3DBE6EFA140C983B317` |
| Deployment guide | `docs/DEPLOYMENT.md` | `88A25035F675F7225CBDBCB048EEB9B7B4D68BBC68B21F0120AF9E8BE2543966` |
| Operations runbook | `docs/OPERATIONS.md` | `0AD486EE576B643A4C97580A367D5EDEDB4AA2A4619D1113F084371020D2486B` |
| Security policy | `docs/SECURITY.md` | `0AC4DA67568B9410E98540E91AB18D1CF78ABBFA3D87EB71179EC6175D316F10` |
| InputRefs content design | `docs/InputRefs_Content_Design.md` | `3F2DBDC453F8E4C148921F77D4DF0805743D6B13786928067ED60FC8DFA35851` |
| Release notes v1 | `docs/RELEASE_NOTES_v1.md` | `90BA6184B749FBCFAD8A07A3ABAC57F4B8B0841F1F15BFAD69688680796F7A11` |
| Reproducibility guide | `docs/REPRODUCIBILITY.md` | `20628762C398E7494FF71F6D24F39B10D1A520AB65D233EFADE73DE68928EFF5` |
| Service runbook | `ly/docs/Service_Runbook.md` | `9B9D4D92DE39C25E72B22BF43E64A210E49D903EDD5867C6C533FC12D9CEE2B5` |
| Phase 6 hardening report | `docs/LY_Production_Ready_Phase6_Hardening_Report.md` | `0F7E8F0DDA7C31E22D9AAEC120EF225F69A24AF805619E22CDA3D2F645E10D3D` |
| Active-learning merged train | `../data/splits_active_learning_v1/dataA_train.parquet` | `194EE3CD56969B2C52F5AD383BF77DF2B6D0666CE254B3AB80991BEA58BD47C5` |
| Active-learning unchanged valid | `../data/splits_active_learning_v1/dataA_valid.parquet` | `D405176F9FC6AD062EBCF9C00FA44984765C0FF3BAAEC4AA83D7357DBAE1F330` |
| Active-learning unchanged test | `../data/splits_active_learning_v1/dataA_test.parquet` | `AC2337582F46629860669F4554D1B6DB04040FF690F1050178B7ACB5ECE9BA98` |
| Active-learning merge stats | `../data/splits_active_learning_v1/active_learning_merge_stats.json` | `A1CACFBE8AE6C8BFB49BE43C04844CE07C19A338AD70C0FFB4737FDB9B3F0067` |
| Active-learning targeted model | `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/model_bundle.joblib` | `988D0F394A79CCB8D87D348FC0F0CA1FAE86F95DF5DE1C13794E4C5B297F5331` |
| Active-learning targeted metrics | `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/metrics.json` | `766D6DA935ED3713FD17F0DC23EFCF2E77C47CFD0F328861FDC64BD2F42E3F9A` |
| Active-learning targeted predictions | `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/test_predictions.parquet` | `406D59F4906ED52F2FBA9873564D095A975243EB1F22ECE32E5D9BD44FDF8FC0` |
| Active-learning targeted embedding weights | `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors` | `7A77D5DA5EE721C7C740E4082447D3026B6521D3EAC5EDB93EDB6AA88F03B7D7` |
| Active-learning targeted tokenizer | `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/tokenizer.json` | `6040BA36E3E2F7B2FA6AE076B69D024A08666BEA4C345105A32E542900FCC7E7` |
| Active-learning targeted TaskPlan smoke | `ly/experiments/gold_test_v1/smoke_task_plan_active_learning_targeted.json` | `8460D055239D6ABA2D11D921001CDE0EFB029A19980892184562572AFA11DC98` |
| Active-learning execution report | `docs/LY_Active_Learning_v1_Execution_Report.md` | `9606432DEB3729A34BE3EA6B0FC9FAD60DFA94734473BE485B1D6B17807DF127` |
| Team Mock integration runner | `integration/team_e2e_mock.py` | `5D0E42EC86E7AC53F250474B28EC2CCB4AB90640A5531963DB7BB0BABF4D3B09` |
| Team Mock integration summary | `integration/reports/mock_5/summary.json` | `A91505E9FD613AF85A5F830E603A42BCF7167025609F7594F73D0D310363F2CC` |
| Integration workspace README | `integration/README.md` | `BEEECB2556439FA1F18DF8769ED85DEA365016BB26A5DE1766A46EE2254840E7` |
| Internal 10-case runner | `integration/team_e2e_internal_10.py` | `C75E597CBFE89D6888F456FD2EF0C1C7638539E07221DC4B553F5A925EBAF0EB` |
| Internal 10-case summary | `integration/reports/internal_10/summary.json` | `09882F7F4A2146033B88D14182064EB3DFDA022870A34E5D5B34E8103CF012AD` |
| Internal 30-case runner | `integration/team_e2e_internal_30.py` | `E63F6360513A994E0E589540075B16E600C4038030305B22E599B206944A7990` |
| Internal 30-case summary | `integration/reports/internal_30/summary.json` | `7720B555DECD6BE03AF23568423149DCB4180FE738CE2E3A1A77B37EB25C30F5` |
| Phase 2 internal integration report | `docs/LY_Production_Ready_Phase2_Internal_Integration_Report.md` | `04EE3AEFA8FB1264C9BA5F90125D91BC7C554335A201E7F827C713EB7475C066` |
| YJR DAG component | `yjr/app/components/dag_view.py` | `8730C3F9C324C4A16DDF2F5102AB0F9F2355129633C86FBDD9F9EC733F307141` |
| YJR DAG tests | `yjr/tests/test_task_plan.py` | `8D80175D17AFE3D8E577DD9BC6ADFD2F04566D1629A9E4D6A0CE421C310D4325` |
| LLC DAG component | `llc/frontend/js/components/dag-view.js` | `1D04CE44606AC59F64B81757838B317425B4B590E958738C5FAEB302D30FE29A` |
| LLC history service | `llc/frontend/js/services/history-service.js` | `6AF50F577602860F359141E62BB72CC16B758806D804A9094627DED5EECC4E49` |
| LLC pipeline page | `llc/frontend/js/pages/pipeline-page.js` | `98C8D2530A9E4F561EB894585A7DA85E634C6DAEAEB24713492265925B614105` |
| LLC DAG CSS | `llc/frontend/css/pipeline.css` | `BA77ABB7E8F2C15124FA226C2DC487AC7DA63966C2A4688BB6A624422448F712` |
| LLC DAG model tests | `llc/frontend/tests/dag-view.mjs` | `670809614DBDF9396A674ED9D571E90CA032CE0F6D1E54D829B78D806898A205` |
| LLC DAG visual tests | `llc/frontend/tests/dag-visual.mjs` | `AF3401FC0D755D18C65D4C30B4A83484A88D8A985310DF59FC544FC8BA6F2312` |
| DAG UI specification | `llc/frontend/docs/DAG_UI_SPEC.md` | `6C4B3AF0CAD57DE60708FE32B9E6C1A7A31242128352DA09DDE0BE3BBF1CE88B` |
| Phase 3 DAG report | `docs/LY_Production_Ready_Phase3_DAG_Report.md` | `4B14A8BED619DA8B5DE65B8E88B9E57E2BD88904404F92352ED200A116BAF979` |
| Direct DAG screenshot | `integration/reports/dag_visual/desktop-direct.png` | `2BDA355FA652ECDB72E91FA02FCDEC9491C6BAE93ECE9123430FA9FD65D08879` |
| 2-step DAG screenshot | `integration/reports/dag_visual/desktop-2-step.png` | `D8702E172439D6FBD4A8A00D85323FD9977BD2041080C0A6B07C25BCA78C85AE` |
| 4-step DAG screenshot | `integration/reports/dag_visual/desktop-4-step.png` | `47900AB467597D5ECC4075F1E37043174BC35593FF3C1BA715966021BFCF158E` |
| Mobile DAG screenshot | `integration/reports/dag_visual/mobile-4-step.png` | `274E3D062EEF56DC13ED8933567C733D34523C88ACC89B8BC7F39F7CFFBCDE3A` |
| Sentence Transformer TaskPlan smoke | `ly/experiments/gold_test_v1/smoke_task_plan_sentence_transformer.json` | `DE95CDEC7444A86B005494DD5428F0A5C5BAEDFCDBEF20CE1B428FE4ACA9028B` |
| Phase 4 remediation report | `docs/LY_Production_Ready_Phase4_Remediation_Report.md` | `70EE80D7E188F2E9AD13017D88DC9BD8AFB0EF2BF74F8F8A779DF023CD51FEAA` |
| Current status review | `docs/LY_Current_Status_Review_v1.md` | `9E680456BB7B65D825FF87DC5C99EEA3CC00B8D30A7EE22EFB5963CEAE6B7F3D` |
| Final review checklist | `docs/LY_Production_Ready_Review_Checklist_v1.md` | `CAB4C14C39E2C5FE838D2BA0EBEBA7743CCBE474FBD21BD9CA2B55DB873CD912` |
| Updated SmartToken README | `README_SmartToken.md` | `E8EB12B733BB55631C31B631E0DA28A27E2AF8DA6BCE085617A03AA6E8B393BB` |
| LLC frontend README | `llc/frontend/README.md` | `4756475956799A27DB7C99EA94137B5B483AACDD1613630A9E137A68AC12702D` |
| LLC frontend package | `llc/frontend/package.json` | `84F435AE82340D1B003573822DE4A993351BB98662BB91EFD70CC3F686B32209` |
| LLC local Qwen test | `llc/frontend/tests/local-qwen.mjs` | `539F6A67DF4C57D5EC41AF848A522661EFFA885B374F36E39FA012245C115DF0` |
| LY module README | `ly/README.md` | `9242832449E994393FCD1E7C9B4A1B9CAA67FD1C3F9540DB267EC2AC2DE1C248` |

---

## 3. Artifact policy

- Model bundles and processed datasets are not committed to Git.
- Any new model artifact must be added to this manifest with:
  - artifact name
  - relative path
  - SHA256
  - model version
  - training data version
  - evaluation set version
- Any new evaluation dataset must be added with:
  - dataset name
  - relative path
  - SHA256
  - source
  - review status
  - split boundary

---

## 4. Pending artifacts

The following artifacts are not yet available and must be added after their corresponding phase is completed:

| Artifact | Expected path | Status |
|---|---|---|
| Independent gold test set | `ly/data/eval/gold_independent/` | Complete: `gold_independent_v1.0.0` |
| Gold test evaluation report | `ly/experiments/gold_test_v1/` | Complete |
| Sentence Transformer models | `ly/experiments/sentence_transformer_v1/` | Not created |
| Real Prompt audit set | `ly/experiments/real_prompt_audit_v1/` | Not created |
| Unified 30-case integration fixtures | `integration/fixtures/unified_30/` | Not created |
| Team integration reports | `integration/reports/` | Not created |
