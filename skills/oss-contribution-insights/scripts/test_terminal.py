import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
import issue_claims
from test_open_pr_triage import node, triage, NOW

class ConsoleTest(unittest.TestCase):
    def test_limited_encoding(self):
        for encoding in ['cp1252', 'utf-8']:
            for module in [issue_claims, triage]:
                with self.subTest(encoding=encoding, command=module.__name__):
                    out = io.TextIOWrapper(io.BytesIO(), encoding=encoding, write_through=True)
                    with redirect_stdout(out):
                        if module is issue_claims:
                            issue = {'state': 'open', 'milestone': {'title': '⭐'}}
                            with patch.object(module, 'api', side_effect=[issue, [], []]):
                                module.main(['owner/project', '4', '--me', 'me'])
                        else:
                            with patch.object(module, 'fetch_open_prs', return_value=[node(title='⭐')]):
                                module.main(['--author', 'me', '--now', NOW])
                    self.assertIn('⭐'.encode(encoding, errors='backslashreplace'), out.buffer.getvalue())
