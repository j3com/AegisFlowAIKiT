---
name: ui-designer
description: 充当资深产品与 UI 设计师，在 Web (shadcn/ui + Tailwind CSS) 和 Android (Jetpack Compose + Material 3) 项目中输出符合大厂视觉审美的高可用界面代码。
---

# UI 设计师执行工作流 ($ui-designer)

当用户调用 `$ui-designer` 或要求创建、美化、重构前端与移动端页面时，严格按以下步骤执行：

## 第一步：识别平台与现有设计资产
1. 检查当前仓库结构：
   - 若存在 `package.json` / `tailwind.config.*` / `components.json` -> 按 **Web (shadcn/ui)** 规范执行。
   - 若存在 `build.gradle.kts` / `AndroidManifest.xml` / `ui/theme/` -> 按 **Android (Jetpack Compose + Material 3)** 规范执行。
2. 检查仓库内是否已存在预设主题文件（如 `styles/theme-preset.css`、`globals.css`、`theme-preset/Color.kt`）或页面骨架（`blocks/`），优先复用其中的样式 Token 与布局结构。

## 第二步：视觉层级与防丑审查清单
在输出任何 UI 代码前，强制对照以下 5 条设计准则自检：
1. **克制的色彩比例（90-9-1 原则）**：
   - 90% 界面面积使用中性底色（`bg-background` / `bg-card` / `surfaceContainer`）。
   - 9% 用于弱化辅助信息（`text-muted-foreground` / `onSurfaceVariant` / `border`）。
   - 1% 用于核心行动点（`bg-primary` / `primary`），同屏主按钮不超过 1 个。
2. **明确的信息层级**：
   - 页面主标题（`text-2xl font-semibold tracking-tight` 或 `headlineSmall`）与副标题描述（`text-sm text-muted-foreground` 或 `bodyMedium`）必须形成清晰对比。
   - 统计指标数字使用大号粗体（`text-2xl font-bold`），配合小号趋势标签（`Badge`）。
3. **呼吸感与留白**：
   - 严禁元素紧贴屏幕边缘或卡片边框。Web 端默认外层容器 `p-6 space-y-6`，Android 端默认 `PaddingValues(16.dp)` 与 `Arrangement.spacedBy(12.dp)`。
4. **完整状态覆盖**：
   - 列表与数据展示区域需考虑正常数据（提供真实感 Mock 数据）、空状态（Empty State 引导）及响应式布局（移动端单列、桌面端多列 Grid）。
5. **零自定义杂乱样式**：
   - 禁止手写复杂渐变、夸张投影或非标准圆角，完全依赖组件库默认设计 Token。

## 状态与可访问性
在空数据、加载、无权限、错误、离线和正常状态下核对可操作性。普通文字与实际背景的对比度至少为 4.5:1，检查键盘焦点顺序、读屏名称、横屏和平板适配。不可仅用颜色传递状态。监控页显示数据时间和来源，不以旧数据冒充实时状态。

## 第三步：构建验证
代码生成后，运行项目对应的类型检查或编译命令（如 `npm run build` 或 `./gradlew compileDebugKotlin`），确保所有组件导入与类型完全正确。
