"""Reproduce explicitly synthetic fixtures; never downloads real datasets."""
import json
from pathlib import Path
from yjr.src.task_decomposer.ml_baselines import LABELS
from yjr.src.model_catalog.catalog import Catalog

ROOT = Path(__file__).parent


def main():
    fixtures = ROOT / 'fixtures'
    fixtures.mkdir(exist_ok=True)
    upstream = ROOT.parent / 'syh' / 'fixtures'
    for source, target in [('03_models_YJR.json', 'models.mock.json'), ('02_task_plan_LY.json', 'TaskPlan.mock.json')]:
        (fixtures / target).write_bytes((upstream / source).read_bytes())
    catalog = Catalog.load(fixtures / 'models.mock.json', allow_unknown_quality=True)
    plan = json.loads((fixtures / 'TaskPlan.mock.json').read_text(encoding='utf-8'))
    matrix = catalog.filter_candidates(plan)
    (fixtures / 'CandidateMatrix.mock.json').write_text(json.dumps(matrix, ensure_ascii=False, indent=2), encoding='utf-8')
    phrases = ['调用工具执行工作流', '编写Python代码调试函数', '比较原因进行逻辑推理', '查找定义提取事实知识',
               '计算增长率求解数学公式', '翻译英文并用中文输出', '理解图片音频视频', '严格按JSON格式限制字数']
    rows = []
    for split, count in [('train', 5), ('val', 2), ('test', 2)]:
        for i, dim in enumerate(LABELS):
            for j in range(count):
                labels = [dim] if j % 2 == 0 else [dim, LABELS[(i+1) % 8]]
                text = phrases[i] + ('；' + phrases[(i+1) % 8] if len(labels) == 2 else '')
                rid = f'synthetic-{split}-{i}-{j}'
                rows.append(dict(id=rid, group_id=rid, split=split, labels=labels, text=f'{text}，合成例子{split}{j}'))
    (fixtures / 'task_labels.synthetic.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
