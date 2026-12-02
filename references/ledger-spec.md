# 活交互账本规范（Living Interaction Ledger Spec）

> **控制论第一性原理**：人类表达意图的高信噪比载体是**自然物理微行为**（点击、粘贴原串、手改单字段、中断叫停），而不是手写冗长提示词；交互决策严格围绕 **1. 金钱/Token**、**2. 信息/数据安全**、**3. 对外操作（跨 Harness 副作用）** 三大授权动因收敛，其余复杂度全部归系统静默承受（`0 Token` 本地确定性优先）。
> **单文档铁律**：每个项目只维护**唯一一份**交互账本（项目已有指定路径如 `docs/03-交互账本.md` 时直接就地升级，未指定时默认使用根目录 `INTERACTION_LEDGER.md`），并将跨界动作盘点与 Mermaid 状态流向图直接内嵌于同一账本，严禁拆出第二份散装 UX 文档或 `流程图.md`。

---

## 标准五段式活账本结构模板

~~~~markdown
# 交互统计账本 (Interaction Ledger)

> **三大必授权动因与 L0–L4 梯度**：**`L0`** 系统静默承受（零弹窗/`0 Token`） · **`L1`** 手势隐式单次授权 · **`L2`** 预填作用域风险签批（认领风险即放行） · **`L3`** 高危不可逆显式确认（缺凭证 Fail-Closed） · **`L4`** 绝对物理底线（禁明文凭据入盘/入 Prompt、禁锁必开端口，同意也阻断）。

## 1. 现行五元意图控制与按需显现契约

| 场景与意图 | 触发微行为（零打字点火） | AI/系统静默注入与自治预执行 | 人的操控手柄（手改硬锁 / 急停切手动） | 三界驻车点 & 事件标识 |
| :--- | :--- | :--- | :--- | :--- |
| 核心连接或AI代办 | 点击唯一核心入口 / 粘贴原始文本 / 遇阻空点 | 静息态零教程；隐式读取平台、当前阶段与故障码，`0 Token` 编译脱敏指令（附禁明文护栏）或直拉默认方案 | 脏输入硬锁 `data-user-dirty` 防轮询覆写；异步探测配取消按钮，`<= 200ms` 无损切回手动输入 | 安全/钱/对外操作不可逆前预填驻车单 · `ui.primary_action` |

## 2. Harness 内外动作与 L0–L4 授权边界全量盘点

| 授权等级 | 触及动因 | 用户交互动作 / 系统承受职责 | 绑定后端路由、能力与前端出口（100% 穷举） | 授权凭证与拒权/异常回退机制 |
| :--- | :--- | :--- | :--- | :--- |
| `L0` 系统静默承受 | 无新增风险（`0 Token`） | 格式解析、脏锁保护、状态同期与回合埋点 | `/api/ux/episode` 等静默接口 | 零弹窗打扰、零外部 Token 消耗 |
| `L1` 手势隐式授权 | 单次只读跨界 | 点击主动作直拉本地客户端或单次只读预检 | `/api/check`、OS scheme 直拉 | 单次手势即授权；中断即时退回手动 |
| `L2` 预填作用域签批 | 金钱/Token · 安全 · 对外 | 认领风险后执行跨界安装、编排或外部提交 | `/api/install`、`vh_...` 能力编排、外部反馈 | 凭票据 / 句柄 / 指纹放行；取消零副作用 |
| `L3` 高危不可逆确认 | 破坏性断连/覆盖/销毁 | 显式确认影响范围与后果才可放行 | `/api/resetpw`、删除/重置/恢复路由 | 缺 `confirm=true` 服务端 Fail-Closed 拦截 |
| `L4` 不可越界物理底线 | 防泄密、防自锁、防伪造 | 即使同意亦物理拦截明文泄漏与高危端口封锁 | `assert_plan_has_no_raw_secrets` / 脱敏器 | 硬拒绝并剥离敏感信息 |

## 3. UX/UI 跨界授权与系统承受状态流向图

~~~mermaid
flowchart TD
    subgraph S1["1. 用户自然微行为层"]
        U_ACT["用户手势: 点击 / 粘贴 / 手改 / 遇阻"]
        U_ABORT["用户刹车: 取消 / 拒绝确认 / 返回"]
    end
    subgraph S2["2. Harness 内系统静默承受层 (L0 · 0 Token · L4 底线)"]
        S_DET["本地确定性处理与脏值硬锁"]
        S_FLOOR["L4 物理底线校验 (禁明文与防自锁)"]
    end
    subgraph S3["3. 三界风险授权闸门 (L1 / L2 / L3)"]
        G_AUTH["L1 手势隐式 · L2 预填签批 · L3 高危确认"]
    end
    subgraph S4["4. Harness 外受控执行与无损回退"]
        EXEC_OK["凭授权票据放行执行 -> 局部刷新"]
        FALLBACK["<= 200ms 释放控件 -> 保留输入与 0 Token 脱敏引导"]
    end
    U_ACT --> S_DET --> S_FLOOR
    S_FLOOR -->|"L0 内部消化"| EXEC_OK
    S_FLOOR -->|"触及金钱/安全/对外"| G_AUTH
    G_AUTH -->|"用户授权"| EXEC_OK
    G_AUTH -->|"用户拒绝"| FALLBACK
    U_ABORT --> FALLBACK
~~~

## 4. 否决墓碑表（Anti-Pattern Tombstones · 防回退硬禁令）

> 新会话动刀前必读：以下方案经实战证伪已砍除，除非第 5 节对应假设被真实数据推翻，严禁以任何形式加回代码。`ux_e2e.py audit <url> --ledger <本文件>` 将直接在真实浏览器中执行第四列断言。

| 墓碑编号 | 已否决反模式（禁止回退） | 认知损耗根因 | 机器断言 (`rule:selector`) |
| :--- | :--- | :--- | :--- |
| `TB-01` | 背景衬底 + 居中圆角白卡片套小卡与胶囊堆叠 | 外框卡片喧宾夺主，造成后台模板压迫感 | `borderless_shell:.stage-card,.hero-stage-card` |
| `TB-02` | 首屏静息态裸露静态教程、选型折叠块或次级管理表 | 用户未发起行为前强行征收阅读注意力税 | `rest_hidden:#ops-workspace,#missing-guidance` |
| `TB-03` | 前置未配时将主按钮设为 `disabled` 或前置弹选择器 | 置灰锁死阻断行为触发链路；前置弹窗每次多收一步选择税 | `primary_enabled:#primary-cta` |
| `TB-04` | 绑定自定义按需补齐的必填表单漏写 `novalidate` | 浏览器原生气泡截胡提交事件，导致就地补齐方案无法显现 | `form_novalidate:#setup-form` |
| `TB-05` | AI 代办提示词缺失禁明文凭据负向护栏或混入密钥载荷 | 外部 AI 无负向边界会诱导用户在对话窗口发送密码或私钥明文 | `prompt_guard:#user-ai-prompt,#ai-prompt-text` |
| `TB-06` | 后台轮询或状态同步强行覆写用户手改脏输入框 | 人刚手动微调参数即被后台静默刷回旧值，剥夺操控权 | `dirty_input_pinned:#quota-threshold,#other-ip` |

## 5. 体验假设与数据翻案阈值（Hypotheses & Thresholds）

> 迭代依据：`ux_e2e.py log <episodes.jsonl> --ledger <本文件>` 自动读取第五列与真实日志对账。样本未达下限或指标未越界时判定 `HOLD`（保持极简勿动）；越界时判定 `FALSIFIED`（启动定向迭代）。

| 假设编号 | 当前极简决策与假设 | 观测指标 | 保持现状条件 | 允许翻案阈值 |
| :--- | :--- | :--- | :--- | :--- |
| `HYP-01` | 首屏收起次级管理区（假设多数访问仅需一键主动作） | 首屏 3 秒直穿率 `fast_pierce_rate` | `< 0.40` 或样本 `< 5` | `fast_pierce_rate >= 0.40 (min_episodes=5)` |
| `HYP-02` | 主按钮直拉平台默认方案（假设默认方案覆盖主流环境） | 默认方案未响应降级率 `scheme_fallback_rate` | `< 0.50` 或尝试 `< 4` | `scheme_fallback_rate >= 0.50 (min_attempts=4)` |
| `HYP-03` | 缺项时就地展开补齐卡与一键复制给 AI 的提示词 | 触发后纯交互放弃率 `ui_abandon_rate` | `< 0.40` 或触发 `< 4` | `ui_abandon_rate >= 0.40 (min_triggers=4)` |
| `HYP-04` | 非红线折叠区不设手动常驻开关（假设低频按需查看即可） | 重复手动切换次数 `repeat_manual_count` | `< 3` 或样本 `< 5` | `repeat_manual_count >= 3 (min_episodes=5)` |
| `HYP-05` | 受阻时动态注入现场状态编译一键 AI 代办提示词 | AI 代办后纯交互放弃率 `ai_abandon_rate` | `< 0.50` 或复制 `< 4` | `ai_abandon_rate >= 0.50 (min_ai_copied=4)` |
~~~~

---

## `ux_e2e.py --ledger` 支持的机器断言原语

1. **墓碑断言（`audit <url> --ledger` 执行）**：
   - `borderless_shell:<sel1>,<sel2>`：页面中匹配到的容器必须无边框（`borderTopWidth === 0px`）且无阴影（`boxShadow === none`）。
   - `rest_hidden:<sel1>,<sel2>`：页面中存在的所有匹配节点在首屏静息态必须不可见（`hidden` / `display:none`）。
   - `primary_enabled:<sel1>,<sel2>`：当页面存在任一候选主入口选择器时，至少一个候选在静息态可见且未 `disabled`。
   - `form_novalidate:<sel1>,<sel2>`：页面中匹配到的 `<form>` 必须已声明 `novalidate`（`noValidate === true`）。
   - `prompt_guard:<sel1>,<sel2>`：页面中匹配的 AI 提示词节点必须包含「严禁/请勿索要明文凭据」负向护栏，且零私钥、云密钥或密码等明文凭据泄漏。
   - `dirty_input_pinned:<sel1>,<sel2>`：页面中匹配的输入框模拟用户编辑（触发 `input` 并失焦）后，触发后台刷新信号（`ux:background-sync` / `refreshState()`）严禁覆写用户手改脏值。
2. **日志翻案阈值（`log <jsonl> --ledger` 执行）**：
   - 语法：`<metric> >= <threshold> (min_<unit>=<N>)`
   - 内置指标：`fast_pierce_rate`、`scheme_fallback_rate`、`ui_abandon_rate`、`ai_abandon_rate`、`repeat_manual_count`、`dead_click_count`。
