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

三条检查命令依次应返回通过、脚号不一致、DMA 冲突。示例使用人工构造的 Protel2 网表夹具，适合离线回归。安装了 EDA 时，可按下一节对真实原理图运行同一个检查入口。

## 在真实 EDA 工程运行

1. 安装或升级到支持 CLI 的嘉立创 EDA 专业版桌面客户端。用本地工程新建或打开一张原理图，点击原理图标签页。测试时可照下表用 MCU 和连接器画两条有实际端点的网络。

   | 网络名 | MCU 位号与物理脚号 | GPIO / 功能 |
   | --- | --- | --- |
   | `UART_TX` | `U1`，30 脚 | `PA9` / `USART0_TX` |
   | `SPI_MISO` | `U1`，27 脚 | `PB14` / `SPI1_MISO` |

2. 从本仓库运行 `python -X utf8 -m mcucheck sessions`，复制该工程的会话 ID。若没有会话，确认桌面编辑器已打开原理图。找不到命令时，给对应子命令加上 `--eda-cli "C:\Program Files\lceda-pro\lceda-pro.exe"`。
3. 运行检查，将 `会话ID` 替换为实际值。

   ```powershell
   python -X utf8 -m mcucheck check --session "会话ID" --config examples/fixtures/normal.json
   python -X utf8 -m mcucheck check --session "会话ID" --config examples/fixtures/shared-dma.json
   ```

4. 第二条会检查两路请求同时使用 DMA 的配置。业务允许时，将其中一路改为轮询并复查。要检查接线问题，在工程副本中把 `UART_TX` 改接到 `PA8`（29 脚），保存后用第一条命令复查。

工具调用 `SCH_ManufactureData.getNetlistFile(..., "Protel2")` 读取网表。需要结构化报告时，在命令末尾加 `--format json`。退出码 `0` 表示支持范围内通过，`1` 表示发现问题，`2` 表示输入有误或部分检查无法完成。

## 配置如何填写

复制 `examples/fixtures/normal.json`，按工程修改。顶层 `mcu` 填 `GD32F303CCT6`，`designator` 填实际位号。每条 `signals` 包含 EDA 中的精确网络名 `net`、外设信号 `signal` 和传输方式 `mode`。通过 DMA 的信号用相同的 `concurrent_group` 表示可能同时启用。不同组若共享一条通道，还需核实固件是否保证互斥。

首版按一个 MCU、默认引脚复用和 SPI 主机模式核对，覆盖 USART0 和 SPI1 的收发信号。固件传输方式及并发关系由配置声明。通过结果仅适用于配置中的信号和已有规则，完整电气验证仍需在硬件和固件环境开展。

## 依据

- 方案背景参考《单片机片内资源冲突自动求解》。本项目实现原理图网表与资源配置的核对。
- [嘉立创 EDA 网表 API](https://prodocs.lceda.cn/cn/api/reference/pro-api.sch_manufacturedata.getnetlistfile.html)
- [兆易创新 GD32F303xx 数据手册，LQFP48 引脚表](https://www.gd32mcu.com/data/documents/datasheet/GD32F303xx%20Datasheet_Rev3.3.pdf#page=43)
- [兆易创新 GD32F30x 用户手册，DMA0 请求映射](https://www.gd32mcu.com/data/documents/userManual/GD32F30x_User_Manual_Rev2.9.pdf#page=219)
- [目标验收表](验收表.md)
