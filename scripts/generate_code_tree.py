import os
import ast
import re

EXCLUDE_DIRS = {'.git', 'node_modules', '__pycache__', '.next', 'dist', 'build', '.github', '.pytest_cache', '.vscode', '.idea'}
EXCLUDE_EXTS = {'.pyc', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.webp', '.mp4', '.webm', '.woff', '.woff2', '.ttf', '.eot', '.db', '.sqlite', '.log', '.lock', '.zip', '.tar', '.gz'}

def get_tree(startpath):
    tree_lines = []
    for root, dirs, files in os.walk(startpath):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith('.')]
        dirs.sort()
        level = root.replace(startpath, '').count(os.sep)
        indent = ' ' * 4 * level
        basename = os.path.basename(root)
        if basename:
            tree_lines.append(f"{indent}{basename}/")
        subindent = ' ' * 4 * (level + 1)
        for f in sorted(files):
            if any(f.endswith(ext) for ext in EXCLUDE_EXTS) or f.startswith('.'):
                continue
            tree_lines.append(f"{subindent}{f}")
    return '\n'.join(tree_lines)

def parse_python_file(filepath):
    info = {'imports': [], 'classes': [], 'functions': [], 'docstring': ''}
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        tree = ast.parse(content)
        info['docstring'] = ast.get_docstring(tree) or ''
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    info['imports'].append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ''
                for alias in node.names:
                    info['imports'].append(f"{module}.{alias.name}")
            elif isinstance(node, ast.ClassDef):
                info['classes'].append(node.name)
            elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                if not node.name.startswith('_') or node.name == '__init__':
                    info['functions'].append(node.name)
    except Exception:
        pass
    return info

def parse_ts_js_file(filepath):
    info = {'imports': [], 'classes': [], 'functions': [], 'interfaces': []}
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        # Imports (basic regex)
        imports = re.findall(r'import\s+(?:type\s+)?(?:{[^}]+}|[^{}\s]+|\*\s+as\s+[^{}\s]+)(?:\s*,\s*(?:{[^}]+}|[^{}\s]+|\*\s+as\s+[^{}\s]+))?\s+from\s+[\'"]([^\'"]+)[\'"]', content)
        # Also dynamic imports
        imports += re.findall(r'import\([\'"]([^\'"]+)[\'"]\)', content)
        info['imports'] = list(set(imports))

        # Classes
        classes = re.findall(r'class\s+(\w+)', content)
        info['classes'] = list(set(classes))

        # Functions / Components
        funcs1 = re.findall(r'function\s+(\w+)', content)
        funcs2 = re.findall(r'(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?(?:<[^>]+>\s*)?(?:\([^)]*\)|[^=]+)\s*=>', content)
        # Next.js default exports
        default_export = re.findall(r'export\s+default\s+(?:function\s+(\w+)|(\w+))', content)
        defaults = [f[0] or f[1] for f in default_export if f[0] or f[1]]
        info['functions'] = list(set(funcs1 + funcs2 + defaults))
        if '' in info['functions']: info['functions'].remove('')

        # Interfaces/Types
        interfaces = re.findall(r'(?:interface|type)\s+(\w+)', content)
        info['interfaces'] = list(set(interfaces))

    except Exception:
        pass
    return info

def summarize_path(relpath, is_ja=True):
    # Auto-generate a brief summary based on file path to give more context
    parts = relpath.split(os.sep)
    summary_ja = ""
    summary_en = ""

    if "backend" in parts:
        if "routers" in parts:
            summary_ja = "APIエンドポイントのルーティング定義"
            summary_en = "API endpoint routing definitions"
        elif "services" in parts:
            summary_ja = "ビジネスロジック・コア機能の実装"
            summary_en = "Business logic and core feature implementation"
        elif "core" in parts:
            summary_ja = "設定、認証、ロギングなどの基盤機能"
            summary_en = "Core utilities like settings, auth, and logging"
        elif "models.py" in relpath:
            summary_ja = "データベースのORMモデル定義"
            summary_en = "Database ORM model definitions"
        else:
            summary_ja = "バックエンドのモジュール"
            summary_en = "Backend module"
    elif "frontend" in parts:
        if "app" in parts:
            summary_ja = "Next.js App Routerのページ/レイアウト定義"
            summary_en = "Next.js App Router page/layout definitions"
        elif "components" in parts:
            summary_ja = "再利用可能なReactコンポーネント"
            summary_en = "Reusable React components"
        elif "hooks" in parts:
            summary_ja = "カスタムReactフック"
            summary_en = "Custom React hooks"
        elif "contexts" in parts:
            summary_ja = "React Contextを用いた状態管理"
            summary_en = "State management using React Context"
        elif "lib" in parts:
            summary_ja = "フロントエンドのユーティリティ・APIクライアント"
            summary_en = "Frontend utilities and API clients"
        elif "types" in parts:
            summary_ja = "TypeScriptの型定義"
            summary_en = "TypeScript type definitions"
        else:
            summary_ja = "フロントエンドのモジュール"
            summary_en = "Frontend module"
    else:
        summary_ja = "プロジェクトの設定やドキュメント、スクリプト"
        summary_en = "Project configuration, documentation, or scripts"

    return summary_ja if is_ja else summary_en

def main():
    startpath = '.'

    docs_ja = ["# SectorTail コードツリーおよび仕様書\n", "## 1. ディレクトリツリー\n", "```text", get_tree(startpath), "```\n", "## 2. 各ファイルの詳細\n"]
    docs_en = ["# SectorTail Code Tree and Specifications\n", "## 1. Directory Tree\n", "```text", get_tree(startpath), "```\n", "## 2. File Details\n"]

    for root, dirs, files in os.walk(startpath):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith('.')]
        dirs.sort()
        for file in sorted(files):
            if any(file.endswith(ext) for ext in EXCLUDE_EXTS) or file.startswith('.'):
                continue

            filepath = os.path.join(root, file)
            relpath = os.path.relpath(filepath, startpath)

            docs_ja.append(f"### `{relpath}`")
            docs_en.append(f"### `{relpath}`")

            docs_ja.append(f"**概要:** {summarize_path(relpath, is_ja=True)}")
            docs_en.append(f"**Summary:** {summarize_path(relpath, is_ja=False)}")

            if file.endswith('.py'):
                info = parse_python_file(filepath)
                if info['docstring']:
                    doc_ja = info['docstring'].strip().split('\n')[0]
                    docs_ja.append(f"- **Docstring:** {doc_ja}")
                    docs_en.append(f"- **Docstring:** {doc_ja}")
                docs_ja.append(f"- **依存関係 (Imports):** {', '.join(info['imports']) if info['imports'] else 'なし'}")
                docs_ja.append(f"- **クラス:** {', '.join(info['classes']) if info['classes'] else 'なし'}")
                docs_ja.append(f"- **関数:** {', '.join(info['functions']) if info['functions'] else 'なし'}\n")

                docs_en.append(f"- **Dependencies (Imports):** {', '.join(info['imports']) if info['imports'] else 'None'}")
                docs_en.append(f"- **Classes:** {', '.join(info['classes']) if info['classes'] else 'None'}")
                docs_en.append(f"- **Functions:** {', '.join(info['functions']) if info['functions'] else 'None'}\n")

            elif file.endswith(('.ts', '.tsx', '.js', '.jsx')):
                info = parse_ts_js_file(filepath)
                docs_ja.append(f"- **依存関係 (Imports):** {', '.join(info['imports']) if info['imports'] else 'なし'}")
                docs_ja.append(f"- **クラス:** {', '.join(info['classes']) if info['classes'] else 'なし'}")
                docs_ja.append(f"- **関数/コンポーネント:** {', '.join(info['functions']) if info['functions'] else 'なし'}")
                docs_ja.append(f"- **インターフェース/型:** {', '.join(info['interfaces']) if info['interfaces'] else 'なし'}\n")

                docs_en.append(f"- **Dependencies (Imports):** {', '.join(info['imports']) if info['imports'] else 'None'}")
                docs_en.append(f"- **Classes:** {', '.join(info['classes']) if info['classes'] else 'None'}")
                docs_en.append(f"- **Functions/Components:** {', '.join(info['functions']) if info['functions'] else 'None'}")
                docs_en.append(f"- **Interfaces/Types:** {', '.join(info['interfaces']) if info['interfaces'] else 'None'}\n")
            else:
                docs_ja.append("- **種別:** その他のファイル\n")
                docs_en.append("- **Type:** Other file\n")

    os.makedirs('docs', exist_ok=True)
    with open('docs/CODE_TREE_ja.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(docs_ja))
    with open('docs/CODE_TREE_en.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(docs_en))

if __name__ == '__main__':
    main()
