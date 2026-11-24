"""python -m syh.handoff validate|optimize|run DIRECTORY [--mock] [--output-dir DIR]."""
import argparse
import json
from pathlib import Path
from syh.src.contracts import ContractError
from syh.src.handoff import Handoff
from syh.src.mocks import MockAdapter, mock_messages, mock_counter
from syh.src.optimizer.costs import CostPolicy


def main(argv=None):
    parser = argparse.ArgumentParser(description='V1.7 file handoff acceptance; --mock never calls providers')
    parser.add_argument('action', choices=('validate', 'optimize', 'run'))
    parser.add_argument('directory', type=Path)
    parser.add_argument('--mock', action='store_true', help='explicit synthetic quality/LLM mode')
    parser.add_argument('--mock-failure', action='store_true', help='replay supplied failure sample first (requires --mock)')
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args(argv)
    report = {'tool': 'SYH handoff acceptance', 'mock': args.mock}
    try:
        if args.mock_failure and not args.mock:
            raise ContractError('--mock-failure requires --mock')
        if args.action == 'run' and not args.mock:
            raise ContractError('CLI execution requires --mock; inject LLC Adapter via Handoff.service for real execution')
        bundle = Handoff.load(args.directory)
        report.update(status='validated', request_id=bundle.data['request']['request_id'], source_sha256=bundle.hashes)
        outputs = {}
        policy = CostPolicy(allow_unknown_quality=args.mock)
        if args.action != 'validate':
            decision = bundle.optimize(policy=policy)
            outputs['OptimizationDecision.json'] = decision
            report['status'] = decision['status']
        if args.action == 'run':
            # Both templates come from this supplied handoff, not built-in fixtures.
            class ReplayAdapter(MockAdapter):
                def call_llm(self, **kwargs):
                    if not self.responses:
                        self.responses.append(bundle.data['success'])
                    return super().call_llm(**kwargs)
            adapter = ReplayAdapter([bundle.data['failure']] if args.mock_failure else [])
            service = bundle.service(adapter=adapter, build_messages=mock_messages,
                                     count_input_tokens=mock_counter, policy=policy,
                                     log_path=args.output_dir / 'calls.mock.jsonl' if args.output_dir else None)
            result = service.run(bundle.data['request'])
            outputs['RunResult.json'] = result
            report.update(status=result['status'], mock_call_count=len(adapter.calls))
        if args.output_dir:
            # Never overwrite upstream handoff files or run their Python scripts.
            args.output_dir.mkdir(parents=True, exist_ok=True)
            for filename, value in dict(outputs, **{'handoff_report.json': report}).items():
                (args.output_dir / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
        print(json.dumps(dict(report, **outputs), ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if report['status'] in ('validated', 'feasible', 'completed') else 1
    except (ContractError, OSError) as exc:
        report.update(status='failed', error={'code': getattr(exc, 'code', 'INVALID_REQUEST'), 'message': str(exc)})
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
