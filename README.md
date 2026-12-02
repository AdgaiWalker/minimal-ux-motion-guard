# Minimal UX Motion Guard

> **用尽量少的注意力，创造更多的价值。**
> 一套遵循「目的 -> 结果 -> 怎么办」架构，面向 AI 产品与前端界面的极简交互重构、物理光学动效与行为控 AI 闭环审查技能。

## 核心能力（0 ~ 5 收敛体系）

- **0. 防伪极简熔断**：死守“减少交互成本”目的，禁止退化为无字猜谜图标，严禁在代码中静默豁免规则。
- **1. Harness 边界授权分级 (`L0–L4`) 与单文件活账本**：日常格式解析、脏输入锁定与 `0 Token` 自愈全部交由系统静默承受（`L0`/`L1`）；仅在触及 **金钱/Token、信息/数据安全、跨 Harness 对外操作** 时按 `L2`/`L3` 分级驻车签批，并守死 `L4` 物理底线；同一份 `INTERACTION_LEDGER.md`（见 `references/ledger-spec.md`）内聚维护五元意图控制契约 + 全量动作盘点与 Mermaid 跨界授权流向图 + 否决墓碑（含 `single_stroke_border`）+ 数据翻案阈值。
- **2. 按需显现与行为控 AI 闭环**：静息态仅留可点击的核心入口；微行为触发按需显现并隐式注入现场状态编译给 AI（免手写背景 Prompt、零明文泄漏）、手改脏值硬锁防覆写、`<= 200ms` 中断切回手动；内置 WebKit `500ms` IME 回车守卫与 `40px + 150ms` 滚动防抢夺图钉契约。
- **3. 单点注意力、物理动效与光学资产**：单界面主视觉焦点 `<= 1`；随包提供品牌中性 `assets/ui-motion-spec.css` 与 `references/physics-optics-contract.md`，覆盖 5 阶时长、常规贝塞尔 `<= 240ms` 与纯 CSS `linear()` 合成层 `transform` 弹簧释放（`<= 450ms`，`.ux-btn-squish` 非对称按压离合）、Retina 发丝细边、同心圆角、暗色顶光内倒角、单闭合边框、`tabular-nums`、7 档滚动渐隐及骨架屏真值（`2s / linear / 105deg` + RTL `reverse`）。
- **4. 去模板壳与双态 3 秒盲看测试**：砍除 SaaS 卡片套娃壳、解释性拐杖文案与表情包，优先用纯画布留白与细线建立层级。
- **5. 兜底三件套与随包 E2E 账本联检**：预埋脱敏体验回合日志、平滑更新入口与确定性降级 UI；随包自带零依赖 `scripts/ux_probe.js` 与 `scripts/ux_e2e.py`（支持 `check-assets <css_path>` 检测未定义 CSS 变量与孤立 `@keyframes`、`audit <url> --ledger <path>` 墓碑/退化过渡/单闭合边框/`tabular-nums`/`prompt_guard`/`dirty_input_pinned` 巡检、`log <file.jsonl> --ledger <path>` 假设对账及 `compare` 迭代对比）。

## 快速安装

支持 Claude Code、Cursor、Codex、Gemini CLI 等主流 Agent 工具一键安装：

~~~bash
npx skills add AdgaiWalker/minimal-ux-motion-guard
~~~

## 触发示例

- *"用极简交互原则审查这张页面截图，砍掉不涉及三道红线的多余选项并做 3 秒盲看测试。"*
- *"按物理光学契约检查这个组件的按压弹簧、单闭合边框与动态数字，补齐 IME 回车守卫和滚动防抢夺。"*

## License

MIT
