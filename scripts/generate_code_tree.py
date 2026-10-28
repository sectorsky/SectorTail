import os
import ast
import re

EXCLUDE_DIRS = {'.git', 'node_modules', '__pycache__', '.next', 'dist', 'build', '.github', '.pytest_cache', '.vscode', '.idea', 'public'}
EXCLUDE_EXTS = {'.pyc', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.webp', '.mp4', '.webm', '.woff', '.woff2', '.ttf', '.eot', '.db', '.sqlite', '.log', '.lock', '.zip', '.tar', '.gz'}

def analyze_python_file(filepath):
    desc = []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        tree = ast.parse(content)
        docstring = ast.get_docstring(tree)
        if docstring:
            desc.append(f"モジュールのドキュメント: {docstring.strip().split(chr(10))[0]}")

        classes = []
        functions = []
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                classes.append(node.name)
            elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                if not node.name.startswith('_') or node.name == '__init__':
                    functions.append(node.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ''
                imports.append(module)

        if classes:
            desc.append(f"定義されている主なクラス: {', '.join(classes)}")
        if functions:
            desc.append(f"主要な関数: {', '.join(functions)}")
        if imports:
            deps = list(set(imports))
            desc.append(f"依存モジュール: {', '.join(deps)}")

    except Exception as e:
        desc.append("ソースコードの解析に失敗しました。")
    return " ".join(desc) if desc else "このファイルには特定のクラスや関数の定義が見当たりません。"

def analyze_ts_file(filepath):
    desc = []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        # extract comments from first 50 lines
        lines = content.split('\n')[:50]
        comments = []
        for line in lines:
            line = line.strip()
            if line.startswith('//'):
                comments.append(line[2:].strip())
            elif line.startswith('/*') and '*/' in line:
                comments.append(line[2:line.find('*/')].strip())

        if comments:
            desc.append(f"コメント: {comments[0]}")

        classes = re.findall(r'class\s+(\w+)', content)
        if classes:
            desc.append(f"クラス: {', '.join(classes)}")

        funcs1 = re.findall(r'function\s+(\w+)', content)
        funcs2 = re.findall(r'(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?(?:<[^>]+>\s*)?(?:\([^)]*\)|[^=]+)\s*=>', content)
        default_export = re.findall(r'export\s+default\s+(?:function\s+(\w+)|(\w+))', content)
        defaults = [f[0] or f[1] for f in default_export if f[0] or f[1]]
        functions = list(set(funcs1 + funcs2 + defaults))
        if '' in functions: functions.remove('')
        if functions:
            desc.append(f"関数/コンポーネント: {', '.join(functions)}")

        interfaces = re.findall(r'(?:interface|type)\s+(\w+)', content)
        if interfaces:
            desc.append(f"型定義/インターフェース: {', '.join(interfaces)}")

    except Exception:
        desc.append("ソースコードの解析に失敗しました。")
    return " ".join(desc) if desc else "このファイルには特定のクラスや関数の定義が見当たりません。"

def main():
    startpath = '.'

    docs_ja = ["# SectorTail コードツリーおよび仕様書\n\n## 1. ディレクトリツリー\n\n```text\n./"]

    file_details = []

    for root, dirs, files in os.walk(startpath):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith('.')]
        dirs.sort()

        level = root.replace(startpath, '').count(os.sep)
        indent = ' ' * 4 * level
        basename = os.path.basename(root)
        if basename and basename != '.':
            docs_ja.append(f"{indent}{basename}/")

        subindent = ' ' * 4 * (level + 1)
        for f in sorted(files):
            if any(f.endswith(ext) for ext in EXCLUDE_EXTS) or f.startswith('.'):
                continue

            filepath = os.path.join(root, f)
            relpath = os.path.relpath(filepath, startpath)

            docs_ja.append(f"{subindent}{f}")

            detail = f"### `{relpath}`\n"

            if f.endswith('.py'):
                desc = analyze_python_file(filepath)
            elif f.endswith(('.ts', '.tsx', '.js', '.jsx')):
                desc = analyze_ts_file(filepath)
            else:
                desc = "設定ファイルまたはドキュメントファイルです。"

            detail += f"**詳細:** {desc}\n"
            file_details.append(detail)

    docs_ja.append("```\n\n## 2. 各ファイルの詳細\n")
    docs_ja.extend(file_details)

    os.makedirs('docs', exist_ok=True)
    with open('docs/CODE_TREE_ja.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(docs_ja))

if __name__ == '__main__':
    main()
