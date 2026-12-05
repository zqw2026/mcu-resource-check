# 三个离线验收案例

`fixtures` 下的两个网表是按嘉立创 EDA 的 Protel2 文本输出结构编写的合成测试夹具。它们用于验证网表解析和检查规则。实际 EDA 集成可用专业版客户端打开自己的样例原理图，按项目 README 的在线检查步骤复现。

在项目根目录运行以下命令。

```powershell
python -m mcucheck check --netlist examples/fixtures/sample-good.net --config examples/fixtures/normal.json
python -m mcucheck check --netlist examples/fixtures/sample-wrong-pin.net --config examples/fixtures/normal.json
python -m mcucheck check --netlist examples/fixtures/sample-good.net --config examples/fixtures/shared-dma.json
```

| 案例 | 输入变化 | 预期结果 |
|---|---|---|
| 正常 | `UART_TX` 接到 `U1-30`，`SPI_MISO` 接到 `U1-27`，只有 USART 发送使用 DMA | 无问题，退出码 `0` |
| 接线错误 | 保持正常资源配置，把 `UART_TX` 移到 `U1-29` | `pin_mismatch`，实际 `PA8`，预期 `PA9`，退出码 `1` |
| DMA 冲突 | 保持正确接线，把两路 DMA 请求都设为 `capture` 组 | `dma_conflict`，两路请求共享 `DMA0_CH3`，退出码 `1` |

将冲突案例切回 `normal.json`，同一张网表应重新通过。运行 `python -m unittest discover -s tests -v` 可一次核验全部案例。
