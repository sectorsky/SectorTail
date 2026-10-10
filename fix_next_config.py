import re

with open('frontend/next.config.js', 'r') as f:
    content = f.read()

replacement = """
  allowedDevOrigins: (() => {
    const origins = new Set([
      '10.*',
      '172.16.*', '172.17.*', '172.18.*', '172.19.*',
      '172.20.*', '172.21.*', '172.22.*', '172.23.*',
      '172.24.*', '172.25.*', '172.26.*', '172.27.*',
      '172.28.*', '172.29.*', '172.30.*', '172.31.*',
      '192.168.*'
    ]);
    if (process.env.NEXT_ALLOWED_ORIGINS) {
      process.env.NEXT_ALLOWED_ORIGINS.split(',').forEach(s => {
        if (s.trim()) origins.add(s.trim());
      });
    }
    if (process.env.CORS_ORIGINS) {
      process.env.CORS_ORIGINS.split(',').forEach(s => {
        try {
          const url = new URL(s.trim());
          origins.add(url.hostname);
        } catch (e) {
          if (s.trim()) origins.add(s.trim());
        }
      });
    }
    return Array.from(origins);
  })(),
"""

content = re.sub(
    r"allowedDevOrigins:\s*process\.env\.NEXT_ALLOWED_ORIGINS.*?],\n",
    replacement.lstrip(),
    content,
    flags=re.DOTALL
)

with open('frontend/next.config.js', 'w') as f:
    f.write(content)
