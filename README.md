# Minimal UX Motion Guard

> **用尽量少的注意力，创造更多的价值。**
> 一套遵循「目的 -> 结果 -> 怎么办」架构，面向 AI 产品与前端界面的极简交互重构、状态连续性动效与行为控 AI 闭环审查技能。

## 核心能力（0 ~ 5 收敛体系）

- **0. 防伪极简熔断**：死守“减少交互成本”目的，禁止退化为无字猜谜图标，严禁在代码中静默豁免规则。
- **1. Harness 边界授权分级 (`L0–L4`) 与单文件活账本**：日常格式解析、脏输入锁定与 `0 Token` 自愈全部交由系统静默承受（`L0`/`L1`）；仅在触及 **金钱/Token、信息/数据安全、跨 Harness 对外操作** 时按 `L2`/`L3` 分级驻车签批，并守死 `L4` 物理底线；同一份 `INTERACTION_LEDGER.md`（见 `references/ledger-spec.md`）内聚维护五元意图控制契约 + 全量动作盘点与 Mermaid 跨界授权流向图 + 否决墓碑 + 数据翻案阈值。
- **2. 按需显现与行为控 AI 闭环**：静息态仅留可点击的核心入口；微行为触发按需显现并隐式注入现场状态编译给 AI（免手写背景 Prompt、零明文泄漏）、手改脏值硬锁防覆写、`<= 200ms` 中断切回手动。
- **3. 单点注意力与动效基线**：单界面主视觉焦点 `<= 1`；按状态跃迁设计动效，锁死 `120-240ms` 与 `cubic-bezier(0.22, 1, 0.36, 1)` 合成层约束。
- **4. 去模板壳与双态 3 秒盲看测试**：砍除 SaaS 卡片套娃壳、解释性拐杖文案与表情包，优先用纯画布留白与细线建立层级。
- **5. 兜底三件套与随包 E2E 账本联检**：预埋脱敏体验回合日志、平滑更新入口与确定性降级 UI；随包自带零依赖 `scripts/ux_probe.js` 与 `scripts/ux_e2e.py`（支持无头浏览器 `audit <url> --ledger <path>` 墓碑/`prompt_guard`/`dirty_input_pinned` 巡检、`log <file.jsonl> --ledger <path>` 假设与 AI 协同对账及 `compare` 迭代对比）。

## 快速安装

支持 Claude Code、Cursor、Codex、Gemini CLI 等主流 Agent 工具一键安装：

~~~bash
npx skills add AdgaiWalker/minimal-ux-motion-guard
~~~

## 触发示例

- *"用极简交互原则审查这张页面截图，砍掉不涉及三道红线的多余选项并做 3 秒盲看测试。"*
- *"按状态变化检查这个组件的动效，补齐 Agent 超时无声降级方案与手改防覆写保护。"*

## License

MIT
