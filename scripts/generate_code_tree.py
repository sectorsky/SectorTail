import os
import ast
import re

EXCLUDE_DIRS = {'.git', 'node_modules', '__pycache__', '.next', 'dist', 'build', '.github', '.pytest_cache', '.vscode', '.idea'}
EXCLUDE_EXTS = {'.pyc', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.webp', '.mp4', '.webm', '.woff', '.woff2', '.ttf', '.eot', '.db', '.sqlite', '.log', '.lock', '.zip', '.tar', '.gz'}

def summarize_path(relpath, is_ja=True):
    parts = relpath.split(os.sep)
    summary_ja = ""
    summary_en = ""

    if "backend" in parts:
        if "routers" in parts:
            summary_ja = "APIルーティング"
            summary_en = "API Routes"
        elif "services" in parts:
            summary_ja = "ビジネスロジック"
            summary_en = "Business Logic"
        elif "core" in parts:
            summary_ja = "基盤機能"
            summary_en = "Core Utils"
        elif "models.py" in relpath:
            summary_ja = "DBモデル"
            summary_en = "DB Models"
        else:
            summary_ja = "バックエンド"
            summary_en = "Backend"
    elif "frontend" in parts:
        if "app" in parts:
            summary_ja = "ページ/レイアウト"
            summary_en = "Pages/Layouts"
        elif "components" in parts:
            summary_ja = "UIコンポーネント"
            summary_en = "UI Components"
        elif "hooks" in parts:
            summary_ja = "Reactフック"
            summary_en = "React Hooks"
        elif "contexts" in parts:
            summary_ja = "状態管理"
            summary_en = "State Mgmt"
        elif "lib" in parts:
            summary_ja = "ユーティリティ"
            summary_en = "Utilities"
        elif "types" in parts:
            summary_ja = "型定義"
            summary_en = "Type Defs"
        else:
            summary_ja = "フロントエンド"
            summary_en = "Frontend"
    else:
        summary_ja = "設定/ドキュメント"
        summary_en = "Config/Docs"

    return summary_ja if is_ja else summary_en

def generate_detailed_summary(relpath, info, is_ja=True):
    parts = relpath.split(os.sep)
    if not info:
        return "その他の設定・ドキュメントファイルです。" if is_ja else "Other configuration or documentation file."

    base_summary = summarize_path(relpath, is_ja)

    desc_ja = f"このファイルは {base_summary} に関連するモジュールです。"
    desc_en = f"This file is a module related to {base_summary}."

    if 'classes' in info and info['classes']:
        class_list = ', '.join(info['classes'][:3]) + (' など' if len(info['classes'])>3 else '')
        desc_ja += f" 主なクラスとして {class_list} を定義しています。"
        desc_en += f" It defines main classes such as {class_list}."

    if 'functions' in info and info['functions']:
        func_list = ', '.join(info['functions'][:5]) + (' など' if len(info['functions'])>5 else '')
        if is_ja:
            desc_ja += f" 主要な関数/コンポーネントには {func_list} が含まれます。"
        else:
            desc_en += f" Key functions/components include {func_list}."

    if 'imports' in info and info['imports']:
        deps = [d for d in info['imports'] if d and not d.startswith('.')]
        if deps:
            dep_list = ', '.join(deps[:3]) + (' など' if len(deps)>3 else '')
            if is_ja:
                desc_ja += f" 外部との主な依存関係は {dep_list} です。"
            else:
                desc_en += f" Main external dependencies are {dep_list}."

    return desc_ja if is_ja else desc_en

def get_tree(startpath, is_ja=True):
    tree_lines = []
    for root, dirs, files in os.walk(startpath):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith('.')]
        dirs.sort()
        level = root.replace(startpath, '').count(os.sep)
        indent = ' ' * 4 * level
        basename = os.path.basename(root)
        if basename:
            rel = os.path.relpath(root, startpath)
            desc = summarize_path(rel, is_ja)
            tree_lines.append(f"{indent}{basename}/  # {desc}")
        subindent = ' ' * 4 * (level + 1)
        for f in sorted(files):
            if any(f.endswith(ext) for ext in EXCLUDE_EXTS) or f.startswith('.'):
                continue
            rel = os.path.relpath(os.path.join(root, f), startpath)
            desc = summarize_path(rel, is_ja)
            tree_lines.append(f"{subindent}{f}  # {desc}")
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

def main():
    startpath = '.'

    docs_ja = ["# SectorTail コードツリーおよび仕様書\n", "## 1. ディレクトリツリー\n", "```text", get_tree(startpath, True), "```\n", "## 2. 各ファイルの詳細\n"]
    docs_en = ["# SectorTail Code Tree and Specifications\n", "## 1. Directory Tree\n", "```text", get_tree(startpath, False), "```\n", "## 2. File Details\n"]

    for root, dirs, files in os.walk(startpath):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith('.')]
        dirs.sort()
        for file in sorted(files):
            if any(file.endswith(ext) for ext in EXCLUDE_EXTS) or file.startswith('.'):
                continue

            filepath = os.path.join(root, file)
            relpath = os.path.relpath(filepath, startpath)

            info = None
            if file.endswith('.py'):
                info = parse_python_file(filepath)
            elif file.endswith(('.ts', '.tsx', '.js', '.jsx')):
                info = parse_ts_js_file(filepath)

            docs_ja.append(f"### `{relpath}`")
            docs_en.append(f"### `{relpath}`")

            docs_ja.append(f"**詳細:** {generate_detailed_summary(relpath, info, is_ja=True)}")
            docs_en.append(f"**Details:** {generate_detailed_summary(relpath, info, is_ja=False)}")

            if info:
                if info.get('docstring'):
                    doc_ja = info['docstring'].strip().split('\n')[0]
                    docs_ja.append(f"- **Docstring:** {doc_ja}")
                    docs_en.append(f"- **Docstring:** {doc_ja}")
                docs_ja.append(f"- **依存関係 (Imports):** {', '.join(info['imports']) if info['imports'] else 'なし'}")
                docs_ja.append(f"- **クラス:** {', '.join(info.get('classes', [])) if info.get('classes') else 'なし'}")
                funcs_label = "関数/コンポーネント" if not file.endswith('.py') else "関数"
                funcs_label_en = "Functions/Components" if not file.endswith('.py') else "Functions"
                docs_ja.append(f"- **{funcs_label}:** {', '.join(info.get('functions', [])) if info.get('functions') else 'なし'}")
                docs_en.append(f"- **Dependencies (Imports):** {', '.join(info['imports']) if info['imports'] else 'None'}")
                docs_en.append(f"- **Classes:** {', '.join(info.get('classes', [])) if info.get('classes') else 'None'}")
                docs_en.append(f"- **{funcs_label_en}:** {', '.join(info.get('functions', [])) if info.get('functions') else 'None'}")

                if not file.endswith('.py'):
                    docs_ja.append(f"- **インターフェース/型:** {', '.join(info.get('interfaces', [])) if info.get('interfaces') else 'なし'}\n")
                    docs_en.append(f"- **Interfaces/Types:** {', '.join(info.get('interfaces', [])) if info.get('interfaces') else 'None'}\n")
                else:
                    docs_ja.append("")
                    docs_en.append("")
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
