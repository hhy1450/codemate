import * as vscode from 'vscode';
import * as http from 'http';
import * as https from 'https';
import { URL } from 'url';

// ---------------- 基础设施 ----------------

function baseUrl(): string {
  return (
    vscode.workspace.getConfiguration('codemate').get<string>('baseUrl') ||
    'http://127.0.0.1:8300'
  ).replace(/\/+$/, '');
}

const LANG_MAP: Record<string, string> = {
  python: 'python',
  java: 'java',
  javascript: 'javascript',
  javascriptreact: 'javascript',
  typescript: 'javascript',
  typescriptreact: 'javascript',
  cpp: 'cpp',
  c: 'cpp',
};

// 用 Node 原生 http/https 直连，绕开 VS Code 对 fetch 的代理改装
// （Clash 等系统/TUN 代理会劫持 localhost 请求导致超时）
function api<T>(path: string, body?: object, timeoutMs = 30000,
                onSend?: (req: http.ClientRequest) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const u = new URL(baseUrl() + path);
    const mod = u.protocol === 'https:' ? https : http;
    const data = body ? Buffer.from(JSON.stringify(body), 'utf8') : undefined;
    const req = mod.request(u, {
      method: data ? 'POST' : 'GET',
      headers: data
        ? { 'Content-Type': 'application/json', 'Content-Length': data.length }
        : undefined,
      timeout: timeoutMs,
    }, (res) => {
      let buf = '';
      res.setEncoding('utf8');
      res.on('data', (c) => (buf += c));
      res.on('end', () => {
        let j: any;
        try { j = JSON.parse(buf); }
        catch { return reject(new Error(`响应非JSON(${res.statusCode}): ${buf.slice(0, 80)}`)); }
        if ((res.statusCode || 0) >= 400) reject(new Error(j?.detail || `HTTP ${res.statusCode}`));
        else resolve(j as T);
      });
    });
    req.on('timeout', () => req.destroy(new Error(`连接超时 ${timeoutMs}ms`)));
    req.on('error', (e) => reject(e));
    if (onSend) onSend(req);
    if (data) req.write(data);
    req.end();
  });
}

let indexedProject: string | null = null;

let log: vscode.OutputChannel;
function dbg(msg: string) {
  log?.appendLine(`[${new Date().toLocaleTimeString()}] ${msg}`);
}

function currentProjectPath(): string | null {
  const folders = vscode.workspace.workspaceFolders;
  return folders && folders.length > 0 ? folders[0].uri.fsPath : null;
}

// ---------------- 内联补全（要求 3） ----------------

class CodeMateCompletionProvider implements vscode.InlineCompletionItemProvider {
  async provideInlineCompletionItems(
    doc: vscode.TextDocument,
    position: vscode.Position,
    context: vscode.InlineCompletionContext,
    token: vscode.CancellationToken
  ): Promise<vscode.InlineCompletionItem[] | null> {
    if (!vscode.workspace.getConfiguration('codemate').get<boolean>('completionEnabled')) {
      return null;
    }
    const language = LANG_MAP[doc.languageId.toLowerCase()];
    if (!language) {
      return null;
    }
    // 只在行内/换行后的正常触发场景请求；避免每次按键都打后端
    if (context.triggerKind === vscode.InlineCompletionTriggerKind.Invoke && !context.selectedCompletionInfo) {
      // Alt+\ 强制触发也允许
    }
    const fullText = doc.getText();
    const offset = doc.offsetAt(position);
    const prefix = fullText.slice(0, offset);
    const suffix = fullText.slice(offset);
    const ac = new AbortController();
    token.onCancellationRequested(() => ac.abort());
    const timer = setTimeout(() => ac.abort(), 15000);
    const t0 = Date.now();
    dbg(`补全请求: ${doc.uri.fsPath} L${position.line + 1} (${context.triggerKind === 1 ? '自动' : '手动'})`);
    try {
      const body = {
        prefix,
        suffix,
        language,
        path: doc.uri.fsPath,
        project_path: indexedProject,
      };
      const data = await api<{ completion: string }>('/api/complete', body, 14000,
        (req) => token.onCancellationRequested(() => req.destroy(new Error('编辑器取消(你继续输入或移动了光标)'))));
      if (!data.completion) {
        dbg('返回空补全');
        return null;
      }
      dbg(`命中: ${Date.now() - t0}ms → ${JSON.stringify(data.completion.slice(0, 60))}`);
      // 光标所在行的缩进：模型返回的首行通常不带缩进（假设光标已在缩进后），
      // 若当前行有缩进而补全首行没有，则补齐缩进，保证原地续写而非换行顶格
      const linePrefix = doc.lineAt(position).text.slice(0, position.character);
      const indent = (linePrefix.match(/^[ \t]*/) || [''])[0];
      let comp = data.completion;
      if (!comp.startsWith('\n') && indent && !/^[ \t]/.test(comp)) {
        comp = indent + comp;
      }
      return [
        new vscode.InlineCompletionItem(comp, new vscode.Range(position, position)),
      ];
    } catch (e: any) {
      dbg(`请求失败 (${Date.now() - t0}ms): ${e?.name || ''} ${e?.message || e} [${baseUrl()}]`);
      return null;
    } finally {
      clearTimeout(timer);
    }
  }
}

// ---------------- 结果面板 ----------------

let panel: vscode.WebviewPanel | undefined;

function showResult(title: string, markdown: string) {
  if (!panel) {
    panel = vscode.window.createWebviewPanel(
      'codemate', 'CodeMate', vscode.ViewColumn.Beside, { enableScripts: false }
    );
    panel.onDidDispose(() => (panel = undefined));
  }
  panel.title = `CodeMate · ${title}`;
  panel.webview.html = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
    body{font-family:var(--vscode-font-family);padding:0 18px;line-height:1.6}
    pre{background:var(--vscode-textCodeBlock-background);padding:10px;border-radius:6px;overflow:auto}
    code{font-family:var(--vscode-editor-font-family)}
    </style></head><body><h3>${title}</h3>${markdown}</body></html>`;
  panel.reveal(vscode.ViewColumn.Beside);
}

function escapeHtml(s: string): string {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function mdToHtml(md: string): string {
  // 极简 markdown：代码块 / 标题 / 列表 / 段落
  const blocks: string[] = [];
  let html = md.replace(/```(\w*)\n([\s\S]*?)```/g, (_m, _lang, code) => {
    blocks.push(`<pre><code>${escapeHtml(code)}</code></pre>`);
    return `\u0000${blocks.length - 1}\u0000`;
  });
  html = escapeHtml(html)
    .replace(/^### (.*)$/gm, '<h4>$1</h4>')
    .replace(/^## (.*)$/gm, '<h3>$1</h3>')
    .replace(/^\d+\. (.*)$/gm, '&nbsp;&nbsp;$1<br/>')
    .replace(/^- (.*)$/gm, '&bull; $1<br/>')
    .replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
    .replace(/`([^`]+)`/g, '<code>$1</code>');
  return html.replace(/\u0000(\d+)\u0000/g, (_m, i) => blocks[+i]);
}

function selectionOrDoc(): { code: string; language: string; file: string } | null {
  const editor = vscode.window.activeTextEditor;
  if (!editor) return null;
  const sel = editor.selection;
  const code = sel && !sel.isEmpty ? editor.document.getText(sel) : editor.document.getText();
  const language = LANG_MAP[editor.document.languageId.toLowerCase()] || 'python';
  return { code, language, file: editor.document.uri.fsPath };
}

// ---------------- 激活 ----------------

export function activate(context: vscode.ExtensionContext) {
  log = vscode.window.createOutputChannel('CodeMate');
  context.subscriptions.push(log);
  dbg('CodeMate 插件已激活');
  const langs = Object.keys(LANG_MAP).filter((k) => !k.includes('react'));
  context.subscriptions.push(
    vscode.languages.registerInlineCompletionItemProvider(
      langs.map((l) => ({ language: l })), new CodeMateCompletionProvider())
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('codemate.ping', async () => {
      const t0 = Date.now();
      try {
        const h = await api<any>('/api/health', undefined, 5000);
        vscode.window.showInformationMessage(
          `CodeMate 后端正常 (${Date.now() - t0}ms)：${h.model} · provider=${h.provider}`);
      } catch (e: any) {
        vscode.window.showErrorMessage(`CodeMate 后端不通: ${e?.message || e} (${baseUrl()})`);
      }
    }),

    vscode.commands.registerCommand('codemate.indexProject', async () => {
      const p = currentProjectPath();
      if (!p) return vscode.window.showWarningMessage('未打开工作区文件夹');
      try {
        const r = await api<{ chunks: number }>('/api/project/index', { path: p }, 120000);
        indexedProject = p;
        vscode.window.showInformationMessage(`CodeMate：已索引 ${p}（${r.chunks} 个代码块），上下文增强已启用`);
      } catch (e: any) {
        vscode.window.showErrorMessage(`CodeMate 索引失败：${e.message}`);
      }
    }),

    vscode.commands.registerCommand('codemate.explain', async () => {
      const ctx = selectionOrDoc();
      if (!ctx) return;
      await withProgress('解释代码', async () => {
        // explain 走 generate 接口的等价路径：这里用 review 之外单开 —— 后端提供 /api/explain 更干净
        const r = await api<{ answer: string }>('/api/explain',
          { code: ctx.code, language: ctx.language }, 90000);
        showResult('代码解释', mdToHtml(r.answer));
      });
    }),

    vscode.commands.registerCommand('codemate.review', async () => {
      const ctx = selectionOrDoc();
      if (!ctx) return;
      await withProgress('审查代码', async () => {
        const r = await api<{ static_findings: any[]; ai_review: string; summary: any }>(
          '/api/review', { code: ctx.code, language: ctx.language }, 90000);
        const table = r.static_findings.length
          ? `<p>静态检查：高 ${r.summary.high} / 中 ${r.summary.medium} / 低 ${r.summary.low}</p>` +
            '<ul>' + r.static_findings.map((f) =>
              `<li>[${f.severity}] L${f.line} ${escapeHtml(f.rule)}: ${escapeHtml(f.message)}</li>`).join('') + '</ul>'
          : '<p>静态检查未发现问题 ✅</p>';
        showResult('代码审查', table + mdToHtml(r.ai_review));
      });
    }),

    vscode.commands.registerCommand('codemate.tests', async () => {
      const ctx = selectionOrDoc();
      if (!ctx) return;
      await withProgress('生成单元测试', async () => {
        const r = await api<{ test_code: string; passed: boolean | null }>(
          '/api/testgen', { code: ctx.code, language: ctx.language }, 180000);
        const badge = r.passed ? '✅ 沙箱验证通过' : (r.passed === false ? '❌ 验证未通过' : '⏭ 未验证');
        showResult('单元测试', `<p>${badge}</p>` + mdToHtml('```' + ctx.language + '\n' + r.test_code + '\n```'));
      });
    }),

    vscode.commands.registerCommand('codemate.fix', async () => {
      const ctx = selectionOrDoc();
      if (!ctx) return;
      const error = await vscode.window.showInputBox({
        prompt: '粘贴报错信息（完整堆栈更好）', placeHolder: 'Traceback ...',
      });
      if (!error) return;
      await withProgress('诊断修复', async () => {
        const r = await api<{ fixed_code: string; explanation: string; verification: any; diff: string }>(
          '/api/fix', { code: ctx.code, language: ctx.language, error }, 120000);
        const v = r.verification?.ran
          ? (r.verification.passed ? '<p>✅ 修复后沙箱运行通过</p>' : '<p>⚠️ 修复后运行仍有问题</p>')
          : '';
        showResult('错误修复',
          mdToHtml(r.explanation) + v +
          mdToHtml('```' + ctx.language + '\n' + r.fixed_code + '\n```') +
          (r.diff ? mdToHtml('```diff\n' + r.diff + '\n```') : ''));
      });
    })
  );

  function withProgress(title: string, task: () => Promise<void>) {
    return vscode.window.withProgress(
      { location: vscode.ProgressLocation.Notification, title: `CodeMate：${title}…` },
      async () => {
        try {
          await task();
        } catch (e: any) {
          vscode.window.showErrorMessage(`CodeMate ${title} 失败：${e.message}`);
        }
      });
  }
}

export function deactivate() {}
