# Mock 输入包

每个案例含 8 份冻结格式 JSON，可直接由 `python -m syh.handoff validate 目录` 验收。

- [sales_2_steps](sales_2_steps/README.md)：增长率计算与中文解释。
- [sorting_2_steps](sorting_2_steps/README.md)：插入排序与复杂度解释。
- [interest_3_steps](interest_3_steps/README.md)：复利计算、解释与翻译。
- [report_4_steps](report_4_steps/README.md)：整理、计算、解释和 JSON 总结。
- [parallel_3_steps](parallel_3_steps/README.md)：两个独立计算节点后汇合；Runner 当前仍串行调度。
- [simple_direct](simple_direct/README.md)：不拆分，subtasks 为空。

真实上游提交时使用其实际输出；不要把这些合成样例当作模型训练或评估结果。
