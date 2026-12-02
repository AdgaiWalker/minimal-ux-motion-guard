---
name: minimal-ux-motion-guard
description: 极简交互、按需显现（行为触发）与状态驱动动效的设计及重构技能。当用户要求新建或重做前端界面、解决页面太乱/像卡片模板、审查或重构 UI/UX 交互流程、砍除多余选项、实现按需显现或行为触发引导（onboarding）、优化前端状态动效、评估 Agent 降级兜底，或提到“盲看测试”、“兜底三件套”、“减少交互成本”、“UI redesign”、“simplify UI”时调用。
---
# Minimal UX Motion Guard

核心使命：**用尽量少的注意力，创造更多的价值**。凡能由系统静默承受或 `0 Token` 本地确定的复杂度一律不打扰人；仅在触及 **1. 金钱/Token**、**2. 信息/数据安全**、**3. 跨 Harness 对外操作** 时按风险分级驻车授权，由人的自然微行为操控 AI。全流程按「**目的**（为何做） -> **结果**（终态画面） -> **怎么办**（行为控 AI 闭环与自动消化）」倒推收敛。

## Mode Routing & Memory Gate（前置分流与思考复用，禁止反问用户）

- **前置读取活账本（必做，防跨会话失忆）**：动手前先读取项目的交互账本（如 `docs/*交互账本*.md` 或 `INTERACTION_LEDGER.md`；不存在时按 [ledger-spec.md](./references/ledger-spec.md) 初始化）。账本「否决墓碑表」已封死的反模式，除非真实日志触发「翻案阈值」，严禁回退复辟。
- **Mode A（从 0 到 1 新建 / 整页重做 / 推翻模板感）**：清空旧 DOM 容器惯性，完整执行「逆向单点建构」与「0 ~ 5 全量规则」。
- **Mode B（单组件微调 / 截图走查 / 纯动效或日志复盘）**：跳过全局更新组件检查，直接执行「0 ~ 4 规则 + 第 5 条局部兜底与账本联检」。

## Steps

### 准备阶段：逆向单点建构（仅 Mode A 启用，严禁前置平铺脑暴）

从空白画布出发，静息态首屏只允许放入**唯一核心行为入口**；任何第二个元素想留在静息态，必须先证明“删掉它核心行为就无法发起”，否则一律转入「人的微行为触发」链路。

### 0. 防伪极简熔断（目的恒定，禁止静默越界）

- 删除文字若会导致低频或高危动作语义歧义，必须保留 2–4 字极简动词，禁止退化为猜谜图标。
- **严禁在代码中静默豁免规则或推翻账本墓碑**：确需打破时，必须凭交互日志证据或显式列出 `冲突项 + 偏离原因 + 替代方案` 交人类拍板。

### 1. Harness 边界授权分级 (`L0–L4`) 与单文件活账本

- **三大动因 + `L0–L4` 授权梯度**：`L0` 系统静默承受（零弹窗/`0 Token` 本地优先：格式清洗、自愈、脏输入锁定）；`L1` 手势隐式单次授权（点即只读探测，禁二次弹窗）；`L2` 预填作用域风险签批（认领金钱/Token、凭据、跨界写入风险凭一次性票据或盲签句柄放行，取消无损回退）；`L3` 高危不可逆显式确认（缺确认凭证服务端 Fail-Closed 拦截）；`L4` 物理底线（禁明文凭据入盘或入 Prompt、禁锁死必开端口，同意也阻断）。
- **单文件活账本契约**（详见 [ledger-spec.md](./references/ledger-spec.md)，严禁另建 `流程图.md` 等散装文档）：内聚维护 **五元意图控制契约** + **Harness 全量动作 `L0–L4` 盘点与 Mermaid 流向图** + **否决墓碑表** (`prompt_guard` / `dirty_input_pinned` / `single_stroke_border`) + **数据翻案阈值表**。

### 2. 按需显现与行为控 AI 闭环（零打字点火 -> 随时抢回方向盘）

- **唯一准入判据**：静息态直接呈现就绪主舞台（零静态教程、零空状态说教、零常驻 AI 条）；任何次级控件与引导必须由人的具体微行为触发，完结即退场；核心入口严禁 `disabled` 死锁。
- **行为控 AI 与微交互守卫**：
  1. **微行为隐式编译**：`0 Token` 本地注入平台、阶段与脱敏故障码，附禁明文护栏；
  2. **手改脏值硬锁（Anti-Clobber）**：人手改即标 `data-user-dirty`，后台轮询严禁覆写（`人手改 > AI/系统推断 > 默认策略`）；
  3. **自治梯度与毫秒级离合**：非红线只读探测静默推进，跨三界前 1 步签批；`AbortController` 取消或拒权时 `<= 200ms` 无损切回手动；
  4. **WebKit IME 与防抢夺图钉**（契约见 [physics-optics-contract.md](./references/physics-optics-contract.md)）：`keydown` 拦 `isComposing || keyCode===229` 及 `compositionend` 后 `< 500ms` 虚假回车；流式日志遵循 `40px` 贴底容差 + `150ms` 用户滚动冷却锁。

### 3. 单点注意力、物理动效与光学资产

- **单屏唯一焦点**：主视觉焦点严格 `<= 1`；引用品牌中性物理光学基准 [ui-motion-spec.css](./assets/ui-motion-spec.css) 与 [physics-optics-contract.md](./references/physics-optics-contract.md)。
- **时长与曲线**：常规贝塞尔 `<= 240ms`（微交互 `60–160ms`，视图切换 `200–240ms`，几何零过冲用 `cubic-bezier(0.16, 1, 0.3, 1)`，标准过渡用 `cubic-bezier(0.22, 1, 0.36, 1)`）；仅纯 CSS `linear()` 合成层 `transform`/`opacity` 弹簧释放允许至 `<= 450ms`（如 `.ux-btn-squish` 非对称按压 `60ms` 塌陷 / `450ms` 回弹，缺失时长 Token 会退化为 `0s`）；`prefers-reduced-motion` 下归零无回弹。
- **光学与骨架真值**：Retina 发丝细边与同心圆角、暗色顶光内倒角、单闭合边框（有边框容器内子按钮禁加外框）、动态数字 `tabular-nums`、7 档感知滚动渐隐；骨架屏锁定 `2s / linear / 105deg` + RTL `reverse`。

### 4. 去模板壳与双态 3 秒盲看测试

- **去卡片模板壳**：砍除解释性副标题与“背景衬底 + 居中白卡套小卡 + 胶囊堆叠”模板壳，用纯画布留白与细分割线建立层级；界面、代码与文档严禁使用 Emoji。
- **双态 3 秒盲看**：遮挡说明文字或剥离 `<p>` 与 `placeholder` 后，3 秒内仅凭空间层级必须一眼锁定唯一核心行为入口。

### 5. 兜底三件套与随包 E2E 账本联检（交付必跑）

- **兜底三件套**：预埋 `0600` 封顶脱敏**交互回合日志**（中文体检单与改造指令）、平滑**更新入口**与零外部依赖**确定性降级 UI**。
- **随包工具实证闭环**（[ux_e2e.py](./scripts/ux_e2e.py) + [ux_probe.js](./scripts/ux_probe.js)）：
  1. 资产校验：`python3 <skill_dir>/scripts/ux_e2e.py check-assets <css_path>` 检查未定义 CSS 变量与孤立 `@keyframes`；
  2. 浏览器联检：`python3 <skill_dir>/scripts/ux_e2e.py audit <url> --ledger <账本路径>` 实测墓碑、退化过渡、`singleStrokeViolations`、`missingTabularNums`、Delta-DOM、`prompt_guard` 与 `dirty_input_pinned`；
  3. 日志对账：`python3 <skill_dir>/scripts/ux_e2e.py log <episodes.jsonl> --ledger <账本路径>` 及 `compare` 前后对比，回写活账本。

## Execution & Output Contract

- **直接编码 / 重做界面时**：先读活账本锁定「主入口 + `L0–L4` 边界 + 墓碑 + 行为控 AI 回路」，改完跑通 `check-assets` 与 `ux_e2e.py audit --ledger` 并更新账本，简明汇报体验价值与实测结果。
- **执行设计审查 / 日志复盘时**：固定输出三段式：**1. 静息态减法与 `L0–L4` 边界缺口表**（`问题定位 | 违背法则/墓碑 | 行为触发与硬锁方案`）；**2. 动效、光学与离合器补丁**；**3. 活账本增量更新**。

## Gotchas

- **死守三道红线与防截胡**：不涉红线的弹窗/选择器一律砍除；自定义缺项表单必设 `novalidate`（报错聚焦首个缺项 + `aria-invalid` + `aria-describedby`）；外部唤起先直拉默认解；严禁伪弹簧预设 `380/18`、严禁静默提交或常规贝塞尔 `> 240ms`。
