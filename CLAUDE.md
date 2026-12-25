# rex-forge

- 全套测试：`.venv/bin/pytest tests/`，12 项。需要先装 CalculiX 等求解器，安装命令见 README。
- 开发中只跑相关文件，例如 `.venv/bin/pytest tests/test_propulsion_1d.py`。`test_sim_pipelines.py` 和 `test_astra_25kn.py` 会启动 CalculiX，只在改了仿真代码或收尾时跑。
- 仿真和验收结论必须来自求解器的真实输出。缺求解器就写“未验证”。
