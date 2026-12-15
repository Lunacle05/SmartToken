"""仅供内部课程工厂使用；HTTP 数据与展示标签均不构成执行许可。"""
from threading import Lock
from optimization.src.contracts import require, tokens


_APPROVAL = object()


class CourseExecution:
    """默认关闭；限额在许可整个生命周期内累计，不随 request_id 重置。"""
    __slots__ = ('_approval', '_adapter', '_max_total_tokens', '_max_calls',
                 '_input_tokens', '_output_tokens', '_reserved', '_calls', '_stopped', '_lock')

    def __init__(self):
        self._approval, self._adapter = None, None
        self._max_total_tokens, self._max_calls = 32768, 16
        self._input_tokens = self._output_tokens = self._reserved = self._calls = 0
        self._stopped = False
        self._lock = Lock()

    def reserve(self, adapter, policy, input_tokens, output_cap):
        validate_course_execution(self, adapter, policy)
        require(tokens(input_tokens) and tokens(output_cap), '课程调用 token 无效')
        amount = input_tokens + output_cap
        with self._lock:
            require(not self._stopped, '课程许可已停止', 'USAGE_UNAVAILABLE')
            require(self._calls < self._max_calls, '课程调用次数已达上限', 'BUDGET_EXCEEDED')
            require(self._input_tokens + self._output_tokens + self._reserved + amount <= self._max_total_tokens,
                    '课程累计 token 预留超过上限', 'BUDGET_EXCEEDED')
            self._calls += 1
            self._reserved += amount
        return amount

    def settle(self, reservation, input_tokens=None, output_tokens=None):
        with self._lock:
            if input_tokens is None or output_tokens is None:
                # 来源未知时不退还预留，也不允许换 request_id 后继续消费。
                self._stopped = True
            else:
                self._reserved -= reservation
                self._input_tokens += input_tokens
                self._output_tokens += output_tokens
                if self._input_tokens + self._output_tokens + self._reserved > self._max_total_tokens:
                    self._stopped = True
            return dict(input_tokens=self._input_tokens, output_tokens=self._output_tokens,
                        total_tokens=self._input_tokens + self._output_tokens,
                        reserved_tokens=self._reserved, calls=self._calls,
                        max_total_tokens=self._max_total_tokens, max_calls=self._max_calls,
                        stopped=self._stopped)


def validate_course_execution(permission, adapter, policy, *, planner_started=False, planner_receipts=()):
    require(type(permission) is CourseExecution and permission._approval is _APPROVAL,
            '课程执行需要显式内部工厂许可')
    require(permission._adapter is adapter, '课程许可与可信 adapter 实例不匹配')
    require(policy.planner is None and planner_started is False and
            isinstance(planner_receipts, (list, tuple)) and not planner_receipts,
            '课程执行严格禁止 planner')
    require(type(policy.max_retries) is int and policy.max_retries == 0, '课程执行禁止重试')


def create_course_service(service, *, trusted_adapter, max_total_tokens=32768, max_calls=16):
    """对已 compose 的真实算法服务授权；仅生成 adapter 可为 Mock，不替换算法。"""
    from optimization.src.service import RunService

    require(isinstance(service, RunService), '课程工厂需要 RunService 实例')
    require(service.adapter is trusted_adapter, '必须显式指定服务的可信 adapter 实例')
    require(service.course_execution is None, '不能重置已有课程许可的累计限额')
    require(tokens(max_total_tokens) and max_total_tokens > 0 and tokens(max_calls) and max_calls > 0,
            '课程累计 token 与调用次数上限必须为正整数')
    permission = CourseExecution()
    permission._approval, permission._adapter = _APPROVAL, trusted_adapter
    permission._max_total_tokens, permission._max_calls = max_total_tokens, max_calls
    validate_course_execution(permission, trusted_adapter, service.policy)
    require(service.planner_receipts is None, '课程执行禁止 planner 回执回调')
    service.course_execution = permission
    service.execution_mode, service.usage_provenance = 'course_mock', 'estimated'
    return service
