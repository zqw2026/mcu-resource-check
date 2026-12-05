# 嘉立创 EDA MCU 接线与 DMA 冲突检查器

#嘉立创EDA AI生态热身赛

检查 GD32F303CCT6（LQFP48）原理图接线与已声明的外设资源。运行时可以从嘉立创 EDA 桌面客户端读取当前原理图网表，也可以读取已有的 Protel2 网表文件。输出中文报告和可供测试脚本读取的 JSON。

## 快速体验

使用 Python 3.10 或更新版本。在本仓库根目录打开 PowerShell，直接运行，所需模块均来自 Python 标准库。

```powershell
python -X utf8 -m mcucheck check --netlist examples/fixtures/sample-good.net --config examples/fixtures/normal.json
python -X utf8 -m mcucheck check --netlist examples/fixtures/sample-wrong-pin.net --config examples/fixtures/normal.json
python -X utf8 -m mcucheck check --netlist examples/fixtures/sample-good.net --config examples/fixtures/shared-dma.json
python -X utf8 -m unittest discover -s tests -v
```

三条检查命令依次应返回通过、脚号不一致、DMA 冲突。这里使用人工构造的 Protel2 网表夹具做离线回归。下一节用两套原生 EDA 工程复现相同结果。

## 在真实 EDA 工程运行

1. 在支持 CLI 的嘉立创 EDA 专业版桌面客户端中打开 [正常接线工程](examples/eda/normal/Normal.eprj3)，点击 `Schematic1` 下的 `P1`。两套示例使用 EDA 器件库中的 GD32F303CCT6 和电阻作为网表端点，供检查演示。请保留 `.eprj3` 与同目录下的 `sch` 文件夹。

   | 网络名 | MCU 位号与物理脚号 | GPIO / 功能 |
   | --- | --- | --- |
   | `UART_TX` | `U1`，30 脚 | `PA9` / `USART0_TX` |
   | `SPI_MISO` | `U1`，27 脚 | `PB14` / `SPI1_MISO` |

2. 从本仓库运行 `python -X utf8 -m mcucheck sessions`，复制该工程的会话 ID。若旧版客户端不返回会话标题，可用 `lceda-pro open --path ".\examples\eda\normal\Normal.eprj3" | Out-String` 打开并从返回的 JSON 复制 `sessionId`，再点击原理图页。找不到命令时，给检查器的对应子命令加上 `--eda-cli "C:\Program Files\lceda-pro\lceda-pro.exe"`。
3. 运行检查，将 `会话ID` 替换为实际值。

   ```powershell
   python -X utf8 -m mcucheck check --session "会话ID" --config examples/fixtures/normal.json
   python -X utf8 -m mcucheck check --session "会话ID" --config examples/fixtures/shared-dma.json
   ```

4. 第二条会报告两路 DMA 请求共用 `DMA0_CH3`。用第一条命令换回正常配置，复查应通过。再打开 [接错脚工程](examples/eda/wrong-pin/WrongPin.eprj3) 的 `P1`，用它的会话 ID 和 `normal.json` 运行，预期报告 `UART_TX` 实际是 `PA8`（29 脚）、预期 `PA9`（30 脚）。

工具调用 `SCH_ManufactureData.getNetlistFile(..., "Protel2")` 读取网表。需要结构化报告时，在命令末尾加 `--format json`。退出码 `0` 表示支持范围内通过，`1` 表示发现问题，`2` 表示输入有误或部分检查无法完成。

两套样例均为检查演示用原理图，范围限于这两条信号，板级与固件运行验证需另行开展。

## 配置如何填写

复制 `examples/fixtures/normal.json`，按工程修改。顶层 `mcu` 填 `GD32F303CCT6`，`designator` 填实际位号。每条 `signals` 包含 EDA 中的精确网络名 `net`、外设信号 `signal` 和传输方式 `mode`。通过 DMA 的信号用相同的 `concurrent_group` 表示可能同时启用。不同组若共享一条通道，还需核实固件是否保证互斥。

首版按一个 MCU、默认引脚复用和 SPI 主机模式核对，覆盖 USART0 和 SPI1 的收发信号。固件传输方式及并发关系由配置声明。通过结果仅适用于配置中的信号和已有规则，完整电气验证仍需在硬件和固件环境开展。

## 依据

- 方案背景参考《单片机片内资源冲突自动求解》。本项目实现原理图网表与资源配置的核对。
- [嘉立创 EDA 网表 API](https://prodocs.lceda.cn/cn/api/reference/pro-api.sch_manufacturedata.getnetlistfile.html)
- [兆易创新 GD32F303xx 数据手册，LQFP48 引脚表](https://www.gd32mcu.com/data/documents/datasheet/GD32F303xx%20Datasheet_Rev3.3.pdf#page=43)
- [兆易创新 GD32F30x 用户手册，DMA0 请求映射](https://www.gd32mcu.com/data/documents/userManual/GD32F30x_User_Manual_Rev2.9.pdf#page=219)
- [目标验收表](验收表.md)
