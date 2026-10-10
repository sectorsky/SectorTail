import re

with open('backend/services/storage/cloud.py', 'r') as f:
    content = f.read()

# Replace the block
target = """from services.storage.base import (
    BaseStorageAdapter,
    BrowseResult,
    ConnectionTestResult,
    RemoteEntry,
    UploadResult,
    ValidationResult,
)"""
content = content.replace(target, "")

target2 = "import re as _re"
content = content.replace(target2, "")

# Insert right after import httpx
insert_idx = content.find("import httpx")
if insert_idx != -1:
    end_idx = content.find('\n', insert_idx) + 1
    content = content[:end_idx] + target2 + "\n" + target + "\n" + content[end_idx:]

with open('backend/services/storage/cloud.py', 'w') as f:
    f.write(content)
