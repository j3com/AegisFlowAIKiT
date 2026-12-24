from templates.themes.colors import THEMES

STACKS = {
    "general": "通用软件项目 (Python / Node / Go / Rust 等)",
    "web": "Web 前端项目 (React / Next.js + shadcn/ui + Tailwind CSS)",
    "android": "Android 原生项目 (Kotlin + Jetpack Compose + Material 3)",
    "robot": "机器人与具身智能 (ROS 2 / C++ / Python 控制与仿真)",
    "backend": "后端微服务与 API (高并发服务 / 数据库 / 容器化)",
    "embedded": "嵌入式与物联网固件 (C / C++ / RTOS / 硬件驱动)",
}

def get_ui_rules_section(stack: str, theme_key: str) -> str:
    theme_label = THEMES[theme_key]["label"]
    if stack == "web":
        return f"""## Web UI 与设计系统硬约束（当前预设主题: {theme_label}）
1. **组件库强制**：所有交互组件（按钮、弹窗、表单、下拉菜单、表格、卡片、侧边栏）必须优先使用 `@/components/ui` 下的 `shadcn/ui` 组件。缺少组件时经确认后执行 `npx shadcn@latest add <组件名>`，严禁手写原生 CSS 造轮子。
2. **颜色语义化与主题联动**：严禁在代码中硬编码十六进制颜色（如 `#2563eb`）或 Tailwind 裸色（如 `bg-blue-500`）。必须全部使用语义化 Token（`bg-background`、`text-foreground`、`bg-card`、`bg-primary`、`text-primary-foreground`、`text-muted-foreground`、`border-border`），确保 `styles/theme-preset.css` 的浅色/深色主题无缝生效。
3. **8pt 网格与留白节奏**：所有内外边距必须是 4 或 8 的倍数（卡片内边距统一 `p-6`，表单项间距 `space-y-4`，区块间距 `gap-6` 或 `gap-8`）。
4. **图表与图标**：图标统一使用 `lucide-react`（常规尺寸 `w-4 h-4`）；数据图表优先使用 `shadcn/ui Charts`（Recharts）并绑定 `--chart-1` ~ `--chart-5` 变量。
5. **区块参考**：新建页面优先复用 `blocks/DashboardBlock.tsx` 与 `blocks/SettingsBlock.tsx` 的层级比例与响应式结构。
"""
    if stack == "android":
        return f"""## Android Compose UI 与设计系统硬约束（当前预设主题: {theme_label}）
1. **Material 3 组件强制**：所有界面必须基于 `androidx.compose.material3` 构建（使用 `Scaffold`、`TopAppBar`、`NavigationBar`、`Card`、`FilledTonalButton` 等标准 M3 组件），严禁混用旧版 `androidx.compose.material`（M2）。
2. **颜色与排版规范**：严禁在 Composable 中硬编码 `Color(0xFF...)` 或 `16.sp`。所有颜色必须引用 `MaterialTheme.colorScheme`（同步自 `theme-preset/Color.kt` 与 `Theme.kt`），所有字号引用 `MaterialTheme.typography`。
3. **8dp 网格与圆角**：所有间距（`padding` / `spacedBy`）必须是 `4.dp` 或 `8.dp` 的倍数（页面左右边距 `16.dp`，卡片内边距 `16.dp`，卡片间距 `12.dp`）。圆角统一使用 `MaterialTheme.shapes`。
4. **双模式预览强制**：每个独立 Screen 或复杂组件文件底部必须附带浅色与深色双模式 `@Preview` 函数。
5. **区块参考**：新建页面优先参考 `blocks/DashboardScreen.kt` 与 `blocks/SettingsScreen.kt` 的布局层级与组件搭配。
"""
    return ""


def generate_agents_md(stack: str, theme_key: str, vue=False) -> str:
    stack_desc = STACKS[stack]
    ui_block = get_ui_rules_section(stack, theme_key)
    if vue:
        stack_desc = "Vue / Nuxt Web"
        ui_block = "## Vue 界面\n遵循项目既有组件库、设计令牌与响应式布局，使用 Vue 原生状态和路由约定。无需引入 React 依赖。\n\n"
    return f"""# AGENTS.md — AI 工程协作与质量门禁

当前技术栈：**{stack_desc}**

## 1. 核心工作流（先读后改，小步验证）
1. **上下文优先**：修改任何代码前，必须先阅读 `CONTEXT.md`、`ARCHITECTURE.md` 与 `TASK_CONTEXT.md`。
2. **最小变更原则**：每次只聚焦一个明确目标，避免无关文件的格式化抖动或跨模块大规模重写。
3. **自检闭环**：代码修改完成后，按变更风险对照 `VERIFICATION_CHEATSHEET.md` 执行适用检查，记录未执行项和原因。

## 2. 工程质量红线
- **禁止残留调试代码**：不得提交临时调试输出、未处理占位符或废代码。保留正式命令行输出、测试断言和受控诊断日志。
- **错误处理完备**：所有异步请求、文件 I/O、硬件通信与外部 API 调用必须包含明确的异常捕获与降级状态提示。
- **提交规范**：Git 提交信息严格遵循 Conventional Commits（`feat:`、`fix:`、`docs:`、`refactor:`、`test:`、`chore:`）。

{ui_block}## 3. 可用本地 Skills（在 Codex 中通过 `$技能名` 调用）
- `$strict-engineering`：执行严谨的代码审查、重构、单元测试编写与 CI 门禁自检。
{"- `$ui-designer`：按项目设计系统、已有组件和主题进行设计与验收。" if stack in ("web", "android") else ""}
"""


def generate_ui_designer_skill(stack: str, theme_key: str) -> str:
    theme_label = THEMES[theme_key]["label"]
    if stack == "web":
        return f"""---
name: ui-designer
description: 使用 shadcn/ui + Tailwind CSS 与预设主题 ({theme_label}) 构建高颜值、零硬编码颜色的现代 Web 界面。
---

# Web UI Designer Skill (shadcn/ui + Tailwind CSS)

当前项目预设主题：**{theme_label}**（色值定义见 `styles/theme-preset.css`）。

## 执行清单
1. **组件优先**：检查 `@/components/ui` 是否已安装所需 `shadcn/ui` 组件（如 `button`, `card`, `input`, `table`, `dialog`, `sheet`, `badge`, `tabs`, `switch`）。缺失时经确认后执行 `npx shadcn@latest add <name>`。
2. **色彩铁律**：
   - 100% 使用语义化类名：`bg-background`、`text-foreground`、`bg-card`、`text-card-foreground`、`bg-primary`、`text-primary-foreground`、`bg-muted`、`text-muted-foreground`、`border-border`。
   - 严禁出现 `bg-blue-500`、`text-gray-700` 或 `#hex` 硬编码色值。
3. **视觉层次与间距**：
   - 采用高信噪比极简布局（参考 Linear / Vercel / Claude 风格），按内容密度和任务优先级留白。
   - 页面主容器使用 `max-w-7xl mx-auto p-6 space-y-6`，卡片内边距固定 `p-6`。
4. **复用页面区块**：搭建后台或设置页时，直接参考 `blocks/DashboardBlock.tsx` 与 `blocks/SettingsBlock.tsx`。状态、权限与重试参考 `blocks/StatusBlock.tsx`。
"""
    return f"""---
name: ui-designer
description: 使用 Jetpack Compose + Material Design 3 与预设主题 ({theme_label}) 构建现代原生 Android 界面。
---

# Android UI Designer Skill (Jetpack Compose + Material 3)

当前项目预设主题：**{theme_label}**（色值与主题定义见 `theme-preset/Color.kt` 与 `theme-preset/Theme.kt`）。

## 执行清单
1. **M3 组件强制**：使用 `Scaffold`、`TopAppBar`、`CenterAlignedTopAppBar`、`NavigationBar`、`Card`、`ElevatedCard`、`FilledTonalButton`、`OutlinedTextField` 等 `androidx.compose.material3` 组件。
2. **Token 铁律**：
   - 颜色全部读取 `MaterialTheme.colorScheme`（`background`、`surfaceContainer`、`primary`、`onPrimary`、`primaryContainer`、`onSurfaceVariant`）。
   - 字体全部读取 `MaterialTheme.typography`（`headlineSmall`、`titleMedium`、`bodyLarge`、`labelMedium`）。
   - 严禁在 UI 代码中直接写 `Color(0xFF...)` 或 `.sp`。
3. **8dp 网格与双模式预览**：
   - 间距严格使用 `4.dp`、`8.dp`、`12.dp`、`16.dp`、`24.dp`。
   - 文件末尾必须提供 `darkTheme = false` 和 `darkTheme = true` 的双 `@Preview`。
4. **复用页面区块**：搭建首页工作台或设置页时，直接参考 `blocks/DashboardScreen.kt` 与 `blocks/SettingsScreen.kt`。监控页参考 `blocks/StatusScreen.kt`，核对横屏和放大字体。
"""


def generate_web_theme_css(theme_key: str) -> str:
    t = THEMES[theme_key]["web"]
    label = THEMES[theme_key]["label"]
    bg_light = t.get("bg_light", "0 0% 100%")
    card_light = t.get("card_light", "0 0% 100%")
    bg_dark = t.get("bg_dark", "240 10% 3.9%")
    card_dark = t.get("card_dark", "240 10% 3.9%")
    return f"""/* 预设主题: {label}
 * 使用方式: 将以下 :root 与 .dark 变量合并到项目的 app/globals.css 或 src/index.css 中
 */

@layer base {{
  :root {{
    --success: 152 76% 25%;
    --warning: 32 91% 30%;
    --error: 0 75% 40%;
    --offline: 215 16% 40%;
    --background: {bg_light};
    --foreground: 240 10% 3.9%;
    --card: {card_light};
    --card-foreground: 240 10% 3.9%;
    --popover: {card_light};
    --popover-foreground: 240 10% 3.9%;
    --primary: {t["primary_light"]};
    --primary-foreground: {t["primary_fg_light"]};
    --secondary: 240 4.8% 95.9%;
    --secondary-foreground: 240 5.9% 10%;
    --muted: 240 4.8% 95.9%;
    --muted-foreground: 240 4% 40%;
    --accent: 240 4.8% 95.9%;
    --accent-foreground: 240 5.9% 10%;
    --destructive: 0 75% 44%;
    --destructive-foreground: 0 0% 98%;
    --border: 240 5.9% 90%;
    --input: 240 5.9% 90%;
    --ring: {t["ring_light"]};
    --radius: 0.65rem;
    --chart-1: {t["primary_light"]};
    --chart-2: 173 58% 39%;
    --chart-3: 197 37% 24%;
    --chart-4: 43 74% 66%;
    --chart-5: 27 87% 67%;
  }}

  .dark {{
    --success: 152 76% 70%;
    --warning: 40 95% 70%;
    --error: 0 88% 75%;
    --offline: 215 20% 75%;
    --background: {bg_dark};
    --foreground: 0 0% 98%;
    --card: {card_dark};
    --card-foreground: 0 0% 98%;
    --popover: {card_dark};
    --popover-foreground: 0 0% 98%;
    --primary: {t["primary_dark"]};
    --primary-foreground: {t["primary_fg_dark"]};
    --secondary: 240 3.7% 15.9%;
    --secondary-foreground: 0 0% 98%;
    --muted: 240 3.7% 15.9%;
    --muted-foreground: 240 5% 64.9%;
    --accent: 240 3.7% 15.9%;
    --accent-foreground: 0 0% 98%;
    --destructive: 0 62.8% 30.6%;
    --destructive-foreground: 0 0% 98%;
    --border: 240 3.7% 15.9%;
    --input: 240 3.7% 15.9%;
    --ring: {t["ring_dark"]};
    --chart-1: {t["primary_dark"]};
    --chart-2: 160 60% 45%;
    --chart-3: 30 80% 55%;
    --chart-4: 280 65% 60%;
    --chart-5: 340 75% 55%;
  }}
}}
"""


def generate_web_blocks() -> dict:
    dashboard_tsx = """import { LayoutDashboard, FolderKanban, Settings, Search, Plus, ArrowUpRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

const METRICS = [
  { label: "活跃项目", value: "24", delta: "+12.5%" },
  { label: "本周任务完成", value: "148", delta: "+8.2%" },
  { label: "系统可用率", value: "99.98%", delta: "稳定" },
  { label: "平均响应耗时", value: "42ms", delta: "-6.4%" },
];

export function DashboardBlock() {
  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* 左侧导航栏 */}
      <aside className="hidden w-64 flex-col border-r border-border bg-card p-6 md:flex">
        <div className="mb-8 flex items-center gap-2 font-semibold tracking-tight">
          <div className="h-6 w-6 rounded-md bg-primary" />
          <span>Workspace Console</span>
        </div>
        <nav className="space-y-2">
          <Button variant="secondary" className="w-full justify-start gap-2">
            <LayoutDashboard className="h-4 w-4" />
            总览仪表盘
          </Button>
          <Button variant="ghost" className="w-full justify-start gap-2 text-muted-foreground">
            <FolderKanban className="h-4 w-4" />
            项目管理
          </Button>
          <Button variant="ghost" className="w-full justify-start gap-2 text-muted-foreground">
            <Settings className="h-4 w-4" />
            系统设置
          </Button>
        </nav>
      </aside>

      {/* 主内容区 */}
      <main className="min-w-0 flex-1 p-6 md:p-8">
        <div className="mx-auto max-w-6xl space-y-6">
          {/* 顶部操作栏 */}
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight">工作台总览</h1>
              <p className="text-sm text-muted-foreground">查看核心业务指标与近期运行动态。</p>
            </div>
            <div className="flex items-center gap-3">
              <div className="relative min-w-0 flex-1 sm:w-64">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
                <Input aria-label="搜索记录" placeholder="搜索记录..." className="pl-9" />
              </div>
              <Button className="gap-2">
                <Plus className="h-4 w-4" />
                新建条目
              </Button>
            </div>
          </div>

          {/* 4 列指标卡片 */}
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {METRICS.map((item) => (
              <Card key={item.label}>
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardDescription>{item.label}</CardDescription>
                  <Badge variant="secondary" className="gap-1 font-normal">
                    {item.delta}
                    <ArrowUpRight className="h-3 w-3" />
                  </Badge>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold tracking-tight">{item.value}</div>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* 主列表卡片 */}
          <Card>
            <CardHeader>
              <CardTitle>最近活动</CardTitle>
              <CardDescription>按时间查看项目成员最近完成的工作。</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between rounded-lg border border-border p-4">
                <div>
                  <p className="font-medium">初始化工程治理与设计系统</p>
                  <p className="text-sm text-muted-foreground">已启用语义化主题变量与组件规范</p>
                </div>
                <Badge>已完成</Badge>
              </div>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
"""

    settings_tsx = """import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";

export function SettingsBlock() {
  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6 md:p-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">偏好设置</h1>
        <p className="text-sm text-muted-foreground">管理账户基础信息与系统通知选项。</p>
      </div>

      {/* 基础资料表单卡片 */}
      <Card>
        <CardHeader>
          <CardTitle>个人资料</CardTitle>
          <CardDescription>更新你在工作区中的显示名称与联系邮箱。</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="displayName">显示名称</Label>
            <Input id="displayName" defaultValue="Product Builder" />
          </div>
          <div className="space-y-2">
            <Label htmlFor="email">联系邮箱</Label>
            <Input id="email" type="email" defaultValue="builder@example.com" />
          </div>
        </CardContent>
        <CardFooter className="border-t border-border pt-6">
          <Button>保存更改</Button>
        </CardFooter>
      </Card>

      {/* 通知开关分组卡片 */}
      <Card>
        <CardHeader>
          <CardTitle>消息通知</CardTitle>
          <CardDescription>配置关键事件与构建状态的提醒方式。</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between rounded-lg border border-border p-4">
            <div className="space-y-1">
              <Label>任务状态提醒</Label>
              <p className="text-sm text-muted-foreground">当自动化流水线或构建完成时发送通知。</p>
            </div>
            <Switch aria-label="任务状态提醒" defaultChecked />
          </div>
          <div className="flex items-center justify-between rounded-lg border border-border p-4">
            <div className="space-y-1">
              <Label>安全审计告警</Label>
              <p className="text-sm text-muted-foreground">检测到异常访问或配置变更时立即提醒。</p>
            </div>
            <Switch aria-label="安全审计告警" defaultChecked />
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
"""
    return {
        "blocks/DashboardBlock.tsx": dashboard_tsx,
        "blocks/SettingsBlock.tsx": settings_tsx,
    }


def generate_android_theme_files(theme_key: str) -> dict:
    t = THEMES[theme_key]["android"]
    label = THEMES[theme_key]["label"]
    bg_light = t.get("bg_light", "0xFFFAFAFA")
    sc_light = t.get("surface_container_light", "0xFFF4F4F5")
    bg_dark = t.get("bg_dark", "0xFF09090B")
    sc_dark = t.get("surface_container_dark", "0xFF18181B")

    color_kt = f"""package __PACKAGE__.ui.theme

import androidx.compose.ui.graphics.Color

// 预设主题: {label}
val PrimaryLight = Color({t["primary_light"]})
val OnPrimaryLight = Color({t["on_primary_light"]})
val PrimaryContainerLight = Color({t["primary_container_light"]})
val OnPrimaryContainerLight = Color({t["on_primary_container_light"]})
val BackgroundLight = Color({bg_light})
val SurfaceContainerLight = Color({sc_light})

val PrimaryDark = Color({t["primary_dark"]})
val OnPrimaryDark = Color({t["on_primary_dark"]})
val PrimaryContainerDark = Color({t["primary_container_dark"]})
val OnPrimaryContainerDark = Color({t["on_primary_container_dark"]})
val BackgroundDark = Color({bg_dark})
val SurfaceContainerDark = Color({sc_dark})
"""

    theme_kt = """package __PACKAGE__.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.dp

val AppLightColorScheme = lightColorScheme(
    primary = PrimaryLight,
    onPrimary = OnPrimaryLight,
    primaryContainer = PrimaryContainerLight,
    onPrimaryContainer = OnPrimaryContainerLight,
    background = BackgroundLight,
    surface = BackgroundLight,
    surfaceContainer = SurfaceContainerLight,
)

val AppDarkColorScheme = darkColorScheme(
    primary = PrimaryDark,
    onPrimary = OnPrimaryDark,
    primaryContainer = PrimaryContainerDark,
    onPrimaryContainer = OnPrimaryContainerDark,
    background = BackgroundDark,
    surface = BackgroundDark,
    surfaceContainer = SurfaceContainerDark,
)

val AppShapes = Shapes(
    small = RoundedCornerShape(8.dp),
    medium = RoundedCornerShape(12.dp),
    large = RoundedCornerShape(16.dp),
)

@Composable
fun AppTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    val colorScheme = if (darkTheme) AppDarkColorScheme else AppLightColorScheme
    MaterialTheme(
        colorScheme = colorScheme,
        shapes = AppShapes,
        content = content
    )
}
"""
    return {
        "theme-preset/Color.kt": color_kt,
        "theme-preset/Theme.kt": theme_kt,
    }


def generate_android_blocks() -> dict:
    dashboard_kt = """package __PACKAGE__.ui.blocks

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import __PACKAGE__.ui.theme.AppTheme

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(onCreateClick: () -> Unit = {}) {
    var selectedTab by remember { mutableIntStateOf(0) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("工作台总览", style = MaterialTheme.typography.titleLarge) }
            )
        },
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = selectedTab == 0,
                    onClick = { selectedTab = 0 },
                    icon = { Icon(Icons.Default.Home, contentDescription = "总览") },
                    label = { Text("总览") }
                )
                NavigationBarItem(
                    selected = selectedTab == 1,
                    onClick = { selectedTab = 1 },
                    icon = { Icon(Icons.Default.Settings, contentDescription = "设置") },
                    label = { Text("设置") }
                )
            }
        },
        floatingActionButton = {
            FloatingActionButton(onClick = onCreateClick) {
                Icon(Icons.Default.Add, contentDescription = "新建")
            }
        }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    MetricCard(
                        title = "活跃项目",
                        value = "24",
                        modifier = Modifier.weight(1f)
                    )
                    MetricCard(
                        title = "完成任务",
                        value = "148",
                        modifier = Modifier.weight(1f)
                    )
                }
            }
            items(3) { index ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceContainer
                    ),
                    shape = MaterialTheme.shapes.medium
                ) {
                    Column(
                        modifier = Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Text(
                            text = "核心任务条目 #${index + 1}",
                            style = MaterialTheme.typography.titleMedium
                        )
                        Text(
                            text = "已分配，等待负责人确认",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun MetricCard(title: String, value: String, modifier: Modifier = Modifier) {
    ElevatedCard(
        modifier = modifier,
        shape = MaterialTheme.shapes.medium
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = value,
                style = MaterialTheme.typography.headlineSmall,
                color = MaterialTheme.colorScheme.primary
            )
        }
    }
}

@Preview(showBackground = true, name = "Light Mode")
@Composable
private fun DashboardScreenLightPreview() {
    AppTheme(darkTheme = false) {
        DashboardScreen()
    }
}

@Preview(showBackground = true, name = "Dark Mode")
@Composable
private fun DashboardScreenDarkPreview() {
    AppTheme(darkTheme = true) {
        DashboardScreen()
    }
}
"""

    settings_kt = """package __PACKAGE__.ui.blocks

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import __PACKAGE__.ui.theme.AppTheme

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen() {
    var taskAlertEnabled by remember { mutableStateOf(true) }
    var securityAlertEnabled by remember { mutableStateOf(true) }

    Scaffold(
        topBar = {
            CenterAlignedTopAppBar(
                title = { Text("偏好设置", style = MaterialTheme.typography.titleLarge) }
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(
                text = "通知与提醒",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.primary
            )
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceContainer
                ),
                shape = MaterialTheme.shapes.large
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    SettingSwitchRow(
                        title = "任务状态提醒",
                        subtitle = "构建或后台任务完成时推送通知",
                        checked = taskAlertEnabled,
                        onCheckedChange = { taskAlertEnabled = it }
                    )
                    HorizontalDivider(modifier = Modifier.padding(vertical = 12.dp))
                    SettingSwitchRow(
                        title = "安全审计告警",
                        subtitle = "检测到异常配置变更时立即提醒",
                        checked = securityAlertEnabled,
                        onCheckedChange = { securityAlertEnabled = it }
                    )
                }
            }
        }
    }
}

@Composable
private fun SettingSwitchRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Column(modifier = Modifier.weight(1f).padding(end = 16.dp)) {
            Text(text = title, style = MaterialTheme.typography.titleMedium)
            Text(
                text = subtitle,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
        Switch(checked = checked, onCheckedChange = onCheckedChange)
    }
}

@Preview(showBackground = true, name = "Light Mode")
@Composable
private fun SettingsScreenLightPreview() {
    AppTheme(darkTheme = false) {
        SettingsScreen()
    }
}

@Preview(showBackground = true, name = "Dark Mode")
@Composable
private fun SettingsScreenDarkPreview() {
    AppTheme(darkTheme = true) {
        SettingsScreen()
    }
}
"""
    return {
        "blocks/DashboardScreen.kt": dashboard_kt,
        "blocks/SettingsScreen.kt": settings_kt,
    }
