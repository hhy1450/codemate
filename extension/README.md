# CodeMate VS Code 插件

智能代码补全（内联灰色幽灵文本，Tab 接受）+ 右键 AI 命令（解释 / 审查 / 生成单测 / 错误修复）+ 项目索引（上下文增强）。

## 使用前提

CodeMate 后端需运行在 `http://127.0.0.1:8300`（项目根目录运行 `scripts\start.cmd`）。
后端地址可在设置中改：`Ctrl+,` 搜索 `codemate.baseUrl`。

## 功能

- **内联补全**：Python / Java / JavaScript / TypeScript / C / C++ 文件中敲代码即出现灰色建议；
  被其它补全插件遮挡时按 `Alt + \` 强制触发。
- **右键 → CodeMate**：解释选中代码 / 审查选中代码 / 生成单元测试（沙箱真实执行）/ 粘贴报错并修复 / 测试后端连通性 / 索引当前项目。

## 开发

```bash
npm.cmd install && npm.cmd run compile   # 编译
npm.cmd exec -- @vscode/vsce package     # 打包 vsix
```
