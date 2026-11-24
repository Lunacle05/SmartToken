import copy

import pytest

from llm.adapter import build_messages


def user_text(instruction, refs=(), **context):
    messages = build_messages(
        dict(instruction=instruction, input_refs=list(refs)), context
    )
    assert [message['role'] for message in messages] == ['system', 'user']
    return messages[1]['content']


def test_nested_json_instruction_and_original_prompt():
    nested = '{"outer":{"inner":{"value":1}}}'
    assert user_text(nested) == nested
    assert user_text('合成子任务', ['original_prompt'], original_prompt=nested) == (
        '原始用户请求：\n' + nested + '\n\n当前子任务：\n合成子任务'
    )


@pytest.mark.parametrize('text', [
    '{{name}}', '{{ user.name }}', '{{Tfoo.output}}', '{{t1.output}}',
    '{{DIRECT.output}}', '{{T1.input}}', 'T1.output', '{{T1.output_extra}}',
    '{value}', '{{', '}}', '{% if enabled %}{{title}}{% endif %}',
])
def test_ordinary_template_text_is_not_a_task_reference(text):
    assert user_text(text) == text


@pytest.mark.parametrize('placeholder', ['{{T12.output}}', '{{ T12.output }}', '{{\nT12.output\t}}'])
def test_declared_reference_with_whitespace_and_multiple_digits(placeholder):
    assert user_text(placeholder + ' / ' + placeholder, ['T12.output'],
                     **{'T12.output': '合成结果'}) == '合成结果 / 合成结果'


@pytest.mark.parametrize('parent', [
    '{"outer":{"inner":{"value":2}}}',
    '{{ ordinary_template }} 与 }}',
    r'合成路径 C:\fixture\1，替换文本 \g<1> 与 $&',
])
@pytest.mark.parametrize('instruction', ['汇总 {{T1.output}}', '汇总合成数据'])
def test_parent_content_is_preserved_verbatim(parent, instruction):
    text = user_text(instruction, ['T1.output'], **{'T1.output': parent})
    expected = ('汇总 ' + parent if '{{T1.output}}' in instruction else
                instruction + '\n\nT1 实际输出：\n' + parent)
    assert text == expected


def test_multiple_parents_are_replaced_or_appended():
    assert user_text('汇总 {{T1.output}}', ['T1.output', 'T2.output'],
                     **{'T1.output': '合成甲', 'T2.output': '合成乙'}) == (
        '汇总 合成甲\n\nT2 实际输出：\n合成乙'
    )
    assert user_text('{{T2.output}} / {{T1.output}}', ['T1.output', 'T2.output'],
                     **{'T1.output': '合成甲', 'T2.output': '合成乙'}) == '合成乙 / 合成甲'


@pytest.mark.parametrize('instruction', ['合成任务', '{{T1.output}}'])
def test_missing_declared_parent_is_rejected(instruction):
    with pytest.raises(ValueError, match='Missing upstream output'):
        user_text(instruction, ['T1.output'])


@pytest.mark.parametrize('refs', [[], ['T1.output']])
@pytest.mark.parametrize('available', [False, True])
def test_undeclared_reference_is_rejected_even_if_present_in_context(refs, available):
    context = {'T1.output': '合成甲'}
    if available:
        context['T99.output'] = '合成未声明内容'
    with pytest.raises(ValueError):
        user_text('汇总 {{T99.output}}', refs, **context)


def test_undeclared_reference_in_original_prompt_is_rejected():
    with pytest.raises(ValueError):
        user_text('合成任务', ['original_prompt'], original_prompt='{{ T99.output }}',
                  **{'T99.output': '合成内容'})


@pytest.mark.parametrize('instruction', ['合成任务', '{{T1.output}}'])
@pytest.mark.parametrize('parent', ['{{T99.output}}', '{{ T99.output }}'])
def test_unresolved_reference_in_parent_content_is_rejected(instruction, parent):
    with pytest.raises(ValueError, match='Unresolved task placeholder'):
        user_text(instruction, ['T1.output'], **{'T1.output': parent})


@pytest.mark.parametrize('refs', [
    ['T1.output', 'T2.output'], ['T2.output', 'T1.output'],
])
@pytest.mark.parametrize('instruction', ['合成任务', '{{T1.output}} / {{T2.output}}'])
def test_parent_content_is_not_recursively_resolved(refs, instruction):
    with pytest.raises(ValueError, match='Unresolved task placeholder'):
        user_text(instruction, refs,
                  **{'T1.output': '{{T2.output}}', 'T2.output': '合成乙'})


def test_build_messages_does_not_mutate_task_or_context():
    task = dict(instruction='汇总 {{T1.output}}', input_refs=['original_prompt', 'T1.output'])
    context = {'original_prompt': '合成请求', 'T1.output': '{"outer":{"value":1}}'}
    original = copy.deepcopy((task, context))
    build_messages(task, context)
    assert (task, context) == original
