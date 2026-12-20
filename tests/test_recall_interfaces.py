import asyncio
import json
import sys
import os
import subprocess
import tempfile
from uuid import uuid4
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class RecallInterfaceTest(unittest.TestCase):
    def test_windows_recall_uses_current_project(self):
        host = Path.home() / '.shipglows/toolchains/powershell/7.6.5/win-x64/pwsh.exe'
        if not host.exists():
            self.skipTest('managed PowerShell unavailable')
        env = dict(os.environ, SHIPGLOWS_MANAGED_PWSH=str(host))
        with tempfile.TemporaryDirectory() as project:
            result = subprocess.run([str(host), '-NoProfile', '-File', str(ROOT / 'cli/windows/shipglows-devserver.ps1'), 'recall', '--query', 'example'], cwd=project, env=env, text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['matches'], [])

    def test_mcp_stdio_does_not_log_query_or_return_unrelated_secret(self):
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError:
            self.skipTest('MCP dependency unavailable')
        query_marker = 'query-marker-73928-private'
        secret_marker = uuid4().hex
        with tempfile.TemporaryDirectory() as project:
            project_path = Path(project)
            (project_path / '.env').write_text('TOKEN=' + secret_marker, encoding='utf-8')
            stderr_path = project_path / 'server.stderr'
            async def exchange():
                params = StdioServerParameters(command=sys.executable, args=[str(ROOT / 'tools/codebase-mcp/server.py'), project])
                with stderr_path.open('w+', encoding='utf-8') as errors:
                    async with stdio_client(params, errlog=errors) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            listed = await session.list_tools()
                            self.assertIn('memory_search', [tool.name for tool in listed.tools])
                            result = await session.call_tool('memory_search', {'query': query_marker})
                            self.assertFalse(result.isError)
                            payload = json.loads(result.content[0].text)
                            self.assertEqual(payload['matches'], [])
                            self.assertNotIn(secret_marker, json.dumps(payload))
                self.assertNotIn(query_marker, stderr_path.read_text(encoding='utf-8'))
            asyncio.run(exchange())
            for path in project_path.rglob('*'):
                if path.is_file() and path.name != '.env':
                    self.assertNotIn(query_marker.encode(), path.read_bytes())

    def test_mcp_declares_read_only_root_scoped_tool(self):
        source = (ROOT / 'tools/codebase-mcp/server.py').read_text(encoding='utf-8')
        self.assertIn('name="memory_search"', source)
        self.assertIn('search_memory(root, arguments["query"], arguments.get("paths"))', source)
        self.assertIn('"find_usages", "memory_search"', source)

if __name__ == '__main__':
    unittest.main()
