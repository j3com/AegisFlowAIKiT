<!-- AI-KIT-UIVERIFY-START -->
## 界面视觉与交互自动化验收规范
- 在完成重要 Web 页面或 Android 界面开发后，调用 `$ui-verify` 技能执行真实渲染截图与布局自检。
- Web 端优先运行 `node scripts/ui_audit.mjs` 生成桌面端（1440x900）、平板（768x1024）与移动端（390x844）的深浅两种主题全页截图，确保零控制台报错、零水平滚动条溢出，并直接检查生成的截图图像确认视觉对齐与对比度。
<!-- AI-KIT-UIVERIFY-END -->
