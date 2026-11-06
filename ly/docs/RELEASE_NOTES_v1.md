# LY v1.0.0 Release Notes

## Highlights

- RunRequest to TaskPlan v1.7 pipeline
- Independent gold evaluation
- Sentence Transformer classifier
- Active-learning targeted update
- Internal 10-case and 30-case integration
- LLC DAG visualization
- Service authentication, rate limiting, and structured logs
- Active-learning v2 pool expansion
- Active-learning v2 IF-only targeted production model
- RealCatalog audit integration
- LLC missing-deliverable interfaces
- Local service metrics collection

## Metrics

- should_split accuracy: 100%
- boundary prompt exact match: 99%
- classifier micro-F1: 0.8426
- classifier macro-F1: 0.8203
- agents F1: 0.6667
- instruction_following F1: 0.6207
- instruction_following F1 after v2: 0.6851

## Known limitations

- LLM adapter is mock in the internal chain.
- No real user-traffic audit set yet.
- `input_refs.content` is unsupported.
- Production monitoring and deployment are not yet fully operational.
- Active-learning v2 is selected and prefilled, but still pending human review.
