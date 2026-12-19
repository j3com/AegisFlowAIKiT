<!-- >>> AI_ENGINEERING_GLOBAL_KIT_START >>> -->
# 全局工程治理与 UI 设计规范（Codex Global Baseline）

## 1. 核心工程质量门禁
- **先读后改**：修改任何文件前，优先检索并阅读相关上下文与现有规范；若当前仓库根目录存在项目级 `AGENTS.md`，项目级规则优先级高于本全局基线。
- **最小必要变更**：严格围绕任务目标修改代码，禁止顺手重构无关文件或引入未经确认的第三方依赖。
- **禁止调试残留**：禁止临时调试输出、硬编码密钥和未处理的占位符。CLI 正式输出及有明确用途的测试、诊断和结构化日志按项目约定保留。
- **闭环自检**：每次完成代码修改后，必须主动运行当前项目的类型检查、构建（Build）或单元测试命令，确认无报错后再交付。

## 2. 默认 UI 设计基线（按产品形态与现有项目约束调整）
### Web 前端（shadcn/ui + Tailwind CSS + Lucide）
- **组件库优先**：所有交互元素（按钮、表单、弹窗、抽屉、表格、卡片、下拉菜单）必须优先使用 `@/components/ui` 下的 `shadcn/ui` 组件，缺件时优先复用项目既有工具链，经确认运行 `npx shadcn@latest add <组件名>` 安装，严禁手写原生 CSS 造轮子。
- **颜色完全语义化**：严禁硬编码十六进制颜色（如 `#3b82f6`）或 Tailwind 裸色（如 `bg-blue-500`）。必须统一使用语义 Token（`bg-background`、`text-foreground`、`bg-primary`、`text-muted-foreground`、`border-border`），确保浅色/深色模式无缝切换。
- **8pt 网格留白**：页面区块间距使用 `gap-6` 或 `gap-8`，卡片内边距统一 `p-6`，表单项间距使用 `space-y-4`。图标统一使用 `lucide-react`（默认 `w-4 h-4`）。

### Android 客户端（Jetpack Compose + Material 3）
- **纯正 Material 3**：所有界面必须基于 `androidx.compose.material3`（`Scaffold`、`TopAppBar`、`NavigationBar`、`Card`、`FilledTonalButton`）构建，严禁混用旧版 Material 2 组件。
- **动态主题引用**：严禁硬编码 `Color(0xFF...)` 与 `16.sp`。所有颜色调用 `MaterialTheme.colorScheme`，所有排版字号调用 `MaterialTheme.typography`，圆角调用 `MaterialTheme.shapes`。
- **8dp 网格与预览**：所有 `padding` 与 `spacedBy` 必须是 `4.dp` 或 `8.dp` 的倍数（页面左右边距 `16.dp`，卡片内边距 `16.dp`）。每个独立 Screen 底部必须附带浅色与深色双模式 `@Preview`。
## 3. 验证与交接
- 按实际证据分别报告测试、构建、安装、设备行为和现场性能。检查未执行时写明原因。
- 开发前核对任务索引和当前上下文。对长期任务使用 `$task-plan`，回归使用 `$regression-check`，审查与发版前分别使用 `$project-audit` 和 `$release-check`。
- 正式构建用 `$release-build`，现场部署用 `$deploy`，验收用 `$deploy-verify`，离线交付用 `$delivery`。先核对项目脚本和授权范围，区分文件安装、服务可用和业务验收。
已接入路线管理的项目先用 $roadmap 读取任务摘要、核对 ROADMAP.md，按需展开证据，复盘后沉淀防复发用例。
<!-- CONDUCT -->
<!-- <<< AI_ENGINEERING_GLOBAL_KIT_END <<< -->
