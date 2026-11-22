"""Authored classroom scenarios and deterministic artifacts; no model execution."""
from decimal import Decimal, ROUND_CEILING
import re

VERSION = 'classroom-artifacts-v2'
SCENARIOS = [
    dict(id='compound', title='编程与复利计算', subtitle='程序、逐年金额与计算检查',
         prompt='请用Python编写复利计算程序，再计算本金2000、年利率5%、3年后的金额。'),
    dict(id='sales', title='销售数据分析', subtitle='汇总、增长率与经营建议',
         prompt='请分析季度销售额[120,150,180,210]，计算总额、平均值和首末增长率，并整理经营建议。'),
    dict(id='sorting', title='数据清洗与排序', subtitle='可运行代码、去重结果与校验',
         prompt='请用Python将数据[8,3,8,1,5,3]去重并升序排序，再计算去重后的总和与平均值。'),
    dict(id='breakeven', title='盈亏平衡测算', subtitle='成本模型、临界销量与结论',
         prompt='请计算固定成本12000、单价80、单位变动成本30时的盈亏平衡销量，并计算销量300时的利润。'),
    dict(id='support', title='客服回答优化', subtitle='回复模板、转交规则与验收用例',
         prompt='请为校园二手书平台设计客服方案：规则为付款后48小时内发货，未发货可取消，已发货需联系人工。请给出回复模板、分流流程和验收用例。'),
]


def artifact(title, body, source, stages, inputs=None):
    return dict(title=title, body=body, source=source, stages=[dict(dimension=d, function=f, output=o)
        for d, f, o in stages], inputs=inputs or {}, provenance='authored_or_deterministic_example')


def labelled(prompt, label):
    match = re.search(label + r'\s*(?:为|是|[:：=])?\s*(-?\d+(?:\.\d+)?)', prompt)
    return Decimal(match.group(1)) if match else None


def build_artifact(prompt):
    """Return substantive artifacts only for supported, unambiguous input shapes."""
    if re.search(r'复利|compound', prompt, re.I):
        principal = labelled(prompt, r'本金')
        rate = labelled(prompt, r'(?:年利率|每期利率|利率)')
        periods_match = re.search(r'(\d+)\s*(?:年后|年|期)', prompt)
        periods = int(periods_match.group(1)) if periods_match else None
        if principal is not None and rate is not None and periods is not None and 0 <= periods <= 100 and principal >= 0 and 0 <= rate <= 100:
            code = ('def compound(principal, rate_percent, periods):\n'
                    '    """rate_percent=5 表示每期 5%；按期复利，不含追加投入。"""\n'
                    '    return principal * (1 + rate_percent / 100) ** periods\n\n'
                    f'print(f"{{compound({principal}, {rate}, {periods}):.2f}}")')
            rows = [f'第 {i} 期：{principal * (1 + rate / 100) ** i:.2f}' for i in range(periods + 1)]
            amount = principal * (1 + rate / 100) ** periods
            calc = '\n'.join(rows) + f'\n终值：{amount:.2f}；累计增加：{amount-principal:.2f}。'
            body = f'复利计算程序\n\n{code}\n\n计算检查\n{calc}\n\n计算口径：每期利率 {rate}%，共 {periods} 期，不含追加本金和手续费。'
            return artifact('复利程序与逐期计算', body, 'deterministic_compound_template', [
                ('coding', '编写复利程序并明确百分数输入口径', code),
                ('math', '逐期计算并核对最终金额', calc)],
                dict(principal=str(principal), rate_percent=str(rate), periods=periods))

    match = re.search(r'[\[【]([^\]】]+)[\]】]', prompt)
    values = None
    if match and re.fullmatch(r'\s*-?\d+(?:\.\d+)?(?:\s*[,，]\s*-?\d+(?:\.\d+)?)*\s*', match.group(1)):
        values = [Decimal(x.strip()) for x in re.split('[,，]', match.group(1))]
    if values and '去重' in prompt and '排序' in prompt:
        clean = sorted(set(values)); total = sum(clean); mean = total / len(clean)
        literal = '[' + ', '.join(str(x) for x in values) + ']'
        code = f'values = {literal}\nclean = sorted(set(values))\nprint(clean)\nprint(sum(clean))\nprint(sum(clean) / len(clean))'
        calc = f'去重升序：[{", ".join(str(x) for x in clean)}]\n元素数：{len(clean)}\n总和：{total}\n平均值：{mean:.4f}\n检查：相邻值严格递增；输出集合与输入集合相同。'
        return artifact('数据清洗程序与统计结果', code+'\n\n'+calc, 'deterministic_sorting_template', [
            ('coding', '编写去重排序程序', code), ('math', '检查去重后的统计结果', calc)], dict(values=[str(x) for x in values]))
    if values and '销售' in prompt:
        total = sum(values); mean = total / len(values)
        growth = (values[-1]-values[0])/values[0]*100 if values[0] else None
        calc = (f'共 {len(values)} 期；总额 {total}；平均每期 {mean:.2f}。\n首期 {values[0]}，末期 {values[-1]}；'
                + (f'首末增长率 {growth:.2f}%。' if growth is not None else '首期为零，增长率无定义。'))
        changes = [b-a for a,b in zip(values, values[1:])]
        report = ('销售简报\n'+calc+'\n相邻期变化：'+', '.join(str(x) for x in changes)
                  +'。\n建议：先对照库存、促销时间和渠道记录解释变化；连续观察后再调整备货。'
                  '\n待补资料：币种、各期时间、毛利和退货数据。仅凭销售额不能判断利润或增长原因。')
        return artifact('销售统计与经营简报', report, 'deterministic_sales_template', [
            ('math', '计算销售总额、均值和首末增长率', calc),
            ('math', '检查数据并整理经营简报', report)], dict(values=[str(x) for x in values]))

    if '盈亏平衡' in prompt:
        fixed = labelled(prompt, '固定成本'); price = labelled(prompt, '单价'); variable = labelled(prompt, '单位变动成本')
        sales = labelled(prompt, '销量')
        if all(x is not None for x in (fixed, price, variable)) and fixed >= 0 and price > variable >= 0:
            margin = price-variable; units = int((fixed/margin).to_integral_value(rounding=ROUND_CEILING))
            calc = f'单位贡献：{price} - {variable} = {margin}。\n盈亏平衡销量：向上取整({fixed} / {margin}) = {units} 件。'
            check = f'{units} 件利润：{margin*units-fixed}；{units-1} 件利润：{margin*(units-1)-fixed}。'
            if sales is not None and sales >= 0:
                check += f'\n销量 {sales} 件时：收入 {price*sales}，总成本 {fixed+variable*sales}，利润 {margin*sales-fixed}。'
            body = calc+'\n'+check+'\n口径：固定成本与销量属于同一期间，价格和单位变动成本不随销量变化；不含税费。'
            return artifact('盈亏平衡与利润测算', body, 'deterministic_breakeven_template', [
                ('math', '建立成本和盈亏平衡模型', calc), ('math', '核对临界销量及给定销量利润', check)],
                dict(fixed=str(fixed), price=str(price), variable=str(variable)))

    if prompt == SCENARIOS[-1]['prompt']:
        rules = '分流流程\n1. 查询订单是否发货。\n2. 未发货：提供取消入口；付款超过48小时则同时转人工查单。\n3. 已发货：转人工处理，附订单号与诉求，不承诺自动退款。'
        replies = ('回复模板\n未发货取消：「订单尚未发货，你可以在订单页申请取消；如入口异常，我会转交人工协助。」'
                   '\n催发货：「平台规则为付款后48小时内发货。请提供订单号；超时订单将转交人工查询。」'
                   '\n已发货：「订单已经发货，我会将订单号和你的诉求转交人工，请勿重复提交。」')
        checks = '验收用例\nA. 付款24小时未发货、要求取消 → 提供取消入口。\nB. 付款49小时未发货 → 转人工查单。\nC. 已发货、要求退款 → 转人工，不承诺退款到账时间。\nD. 无订单号 → 先询问订单号，不猜测订单状态。'
        return artifact('校园二手书客服方案', rules+'\n\n'+replies+'\n\n'+checks, 'authored_support_scenario', [
            ('knowledge', '整理订单规则与分流流程', rules), ('knowledge', '编写客服回复及验收用例', replies+'\n\n'+checks)])
    return None
