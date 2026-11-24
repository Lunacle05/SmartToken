# SYH 配图：仅保留两张PNG

- `01-architecture.png`：整体架构，讲模块职责与交互。
- `03-dfd-level1.png`：一级DFD，讲处理过程、命名数据流、数据存储和外部实体。

`SmartToken-PNG.zip`仅包含上述两张PNG。用户不需要上下文图，已删除并移出生成脚本。PNG尺寸为3840×2160，文字加粗，主色#2F4380，与团队蓝白PPT配色一致。建议各占一页，不要并排缩放。

一级DFD使用Gane–Sarson风格。左下E1为同一用户的重复绘制。D1在本业务范围内只读；D2为方案快照。模型服务是Adapter对接边界，图表示整体目标逻辑方案。

架构图采用概念模块视图；DFD符号参考用户CIO课件ArchitecturesModeling.pdf第8页。复现可运行build_figures.py并使用pdftoppm生成PNG；脚本接受输出目录参数，避免覆盖正在打开的中间PDF。其余矢量文件只是原有编辑源，不属于本次PNG交付包。
