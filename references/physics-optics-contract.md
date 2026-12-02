# 物理与光学交互契约（Physics & Optics Contract）

> 配套资产：[ui-motion-spec.css](../assets/ui-motion-spec.css) · 自检门禁：`python3 scripts/ux_e2e.py check-assets assets/ui-motion-spec.css`

---

## 1. 阻尼比、零过冲禁区与伪预设剔除

二阶阻尼振子计算公式：$\zeta = \frac{c}{2\sqrt{mk}}$，超调量 $M_p = \exp\!\left(\frac{-\pi\zeta}{\sqrt{1-\zeta^2}}\right)$（$\zeta < 1$）。

| 场景类别 | 物理参数 (`stiffness / damping / mass`) 或曲线 | 阻尼比 $\zeta$ | 过冲 | 适用边界 |
| :--- | :--- | :---: | :---: | :--- |
| 零过冲几何位移 / Tooltip / 抽屉 | `--ux-ease-swift`: `cubic-bezier(0.16, 1, 0.3, 1)` | — | `0%` | 选区高亮框、布局边界、浮层定位（禁止任何过冲） |
| 通用退场 / 绘制属性 | `--ux-ease-out`: `cubic-bezier(0.165, 0.84, 0.44, 1)` | — | `~0%` | 描边/填充透明度渐变、淡出退场 |
| 磁吸对齐 | `--ux-ease-snap`: `cubic-bezier(0.32, 0.72, 0, 1)` | — | `0%` | `120ms` 工具条、开关与分段滑块 |
| 面板宽度展开（过阻尼） | `1200 / 80 / 0.1` | `3.652` | `0%` | 侧栏/预览面板宽度调节 |
| 列表错峰入场（临界阻尼） | `300 / 35 / 1.0` | `1.010` | `0%` | 列表 `translateY` + 独立 `opacity` ease-out |
| 局部按钮/图标出入场 | `600 / 30 / 1.0` | `0.612` | `+8.8%` | 仅限小尺寸局部控件 `scale + opacity` |
| 拖拽松手速度落位 | `320 / 28 / 1.0` | `0.783` | `+1.9%` | 仅限拖拽释放回弹（需 `reduced-motion` 跳位兜底） |
| 纯 CSS 按钮按压回弹 | `--ux-ease-spring` (15 阶 `linear()`) + `--ux-dur-slow` (`450ms`) | — | `+9.15%` | 仅限 `.ux-btn-squish` 合成层 `transform` 释放 |

### 硬禁令
1. **剔除伪预设 `380 / 18`**：`stiffness: 380, damping: 18, mass: 1.0`（$\zeta = 0.462$，过冲 `+19.5%`）为无生产调用点的伪预设，严禁使用或将其等同于 `duration: 0.32 / bounce: 0.15`（真实解析值为 `stiffness ≈ 244, damping ≈ 26.6, ζ ≈ 0.85, +0.6%`）。
2. **零过冲禁区**：几何跟随框、高亮边界、面板宽度与列表布局容器严禁使用欠阻尼弹簧（任何过冲都会造成边界错位与视觉晃动）。
3. **非对称按压离合与 Token 耦合**：`.ux-btn-squish` 常态使用 `transform var(--ux-dur-slow) var(--ux-ease-spring)`（`450ms`），`:active` 使用 `var(--ux-dur-fast) ease-out`（`60ms` `scale(0.975)`）。缺失 `--ux-dur-slow` 或 `--ux-dur-fast` 会导致浏览器丢弃整条 `transition` 简写，退化为 `all 0s` 瞬跳；`prefers-reduced-motion: reduce` 下必须归零无回弹。

---

## 2. 三层过渡模型与 `!fresh` 防飞入

| 层 | 属性 | 时长与曲线 | 职责与守卫 |
| :--- | :--- | :--- | :--- |
| **A 几何层** | `left / top / width / height` 或唯一复用节点位移 | `180ms cubic-bezier(0.16, 1, 0.3, 1)` | 仅当 `animate && !fresh` 启用；新挂载节点 (`fresh === true`) 必须直接落位，严禁从 `(0, 0)` 飞入 |
| **B 绘制层** | `background / border-color / opacity` | `200ms ease-out` | hover / active / selected 态描边与填充深度渐变 |
| **C 退场层** | `opacity` | `160ms ease-out`（`180ms` 后移除节点） | `prefers-reduced-motion: reduce` 下直接 `remove()`，不做淡出残留 |

- **节点复用与 Ghost 交接**：同一 DOM 容器切换 key 时复用原节点以保证 CSS transition 连续插值，避免卸载重挂闪烁。

---

## 3. 光学人体工学与单闭合边框

- **单闭合边框原则（Single-Stroke Border）**：有边框的外层容器（卡片、面板、输入终端、`[data-ux-single-stroke]`）内部，次级操作按钮、内联动作与 Chip 严禁再叠加外边框（`border: none`），防止双线套娃。
- **Retina 发丝细边与同心圆角**：`@1x = 1px`、`@2x = 0.5px`、`@3x = calc(1px / 3)`；外层圆角严格遵循 `--ux-radius-outer = calc(var(--ux-radius-inner) + var(--ux-radius-gap))`。
- **深浅色双环浮层投影**：浅色态为外环发丝描边 `0 0 0 1px` + 柔和投影；暗色态逆转为内侧顶光倒角 `inset 0 0 0 1px rgba(255, 255, 255, 0.10)`，避免暗底黑框融边。
- **等宽数字锁定**：日志时间、延迟毫秒、流量与状态指标必须设置 `font-variant-numeric: tabular-nums`（`font-feature-settings: "tnum" 1`），消除数值跳动导致的横向抖动。
- **7 档感知伽马滚动渐隐**：滚动遮罩采用非线性能量斜率（`0% -> 5% -> 15% -> 30% -> 50% -> 70% -> 85% -> 100%`），消除线性双点渐变的马赫带硬边。

---

## 4. 微观交互防御契约

### 4.1 WebKit `500ms` IME 回车守卫
在 macOS/iOS WebKit 下，CJK 输入法按回车确认候选词时，会先派发 `compositionend`，再紧随一个 `isComposing=false` 的 `keydown(Enter)` 导致误提交。
1. **一阶拦截**：`keydown` 中首先拦截 `e.isComposing || e.keyCode === 229`。
2. **二阶 `500ms` 窗口守卫**：监听 `compositionend` 记录 `lastCompositionEnd = performance.now()`；当无修饰键的 `Enter` 在 `now - lastCompositionEnd < 500` 内到达时拦截提交，并将时间戳重置为 `-1`（拦截一次后立即放行后续正常回车）。

### 4.2 `40px + 150ms` 滚动防抢夺图钉
流式输出或日志轮询刷新时严禁抢夺用户手动滚动视角：
1. **用户滚动冷却锁**：用户滚动/滚轮/触控时记录 `lastUserScrollTime = performance.now()`；`150ms` 冷却期内禁止自动吸底。
2. **`40px` 贴底容差**：仅当 `scrollHeight - scrollTop - clientHeight <= 40` 且距上次用户滚动 `>= 150ms` 时允许吸底；否则在 DOM 更新前后保存并恢复 `scrollTop`。

---

## 5. 骨架屏真值与 RTL 镜像

- **地面真值参数**：扫光带 `linear-gradient(105deg, transparent 35%, var(--ux-skeleton-sheen) 50%, transparent 65%)`，动画 `2s linear infinite`（`translate(-100%) -> translate(100%)`）；严禁使用 `1.8s / cubic-bezier / 90deg`。
- **双模呼吸**：`wave` 与 `lockstep` 均驱动 `opacity: 1 -> 0.6 -> 1`（`2s ease-in-out`），`wave` 叠加 `--ux-skel-i * 90ms` 级联延时。
- **RTL 双项同步翻转**：RTL 下除将渐变角度翻转为 `255deg` 外，必须同时设置 `animation-direction: reverse`，否则扫光方向仍为左向右。
- **Reduced Motion 收尾**：`prefers-reduced-motion: reduce` 下呼吸压至 `0.01ms` 单次结束，扫光带直接 `display: none`。
