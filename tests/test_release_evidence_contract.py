"""文档契约回归：仅验证规范覆盖，不代替微信平台实测。"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseEvidenceContractTest(unittest.TestCase):
    def setUp(self):
        self.evidence = (ROOT / 'skills/dev-agentnative-delivery/references/delivery-evidence-package.md').read_text()

    def test_independent_status_fields(self):
        for field in ('upload_status', 'experience_status', 'ui_evidence_status'):
            self.assertIn(field, self.evidence)

    def test_upload_success_evidence_failure(self):
        self.assertIn('上传成功，UI/截图同步失败 | 上传 SUCCESS，UI 证据 FAIL', self.evidence)
        self.assertIn('不报发布失败，整体验收仍未完成', self.evidence)

    def test_upload_failure_screenshot_success(self):
        self.assertIn('上传失败，截图成功 | 上传 FAIL，UI 证据 SUCCESS', self.evidence)
        self.assertIn('截图不能证明目标版本发布', self.evidence)

    def test_unknown_platform_and_experience(self):
        self.assertIn('平台状态未知，截图成功 | 平台 UNKNOWN', self.evidence)
        self.assertIn('上传成功，体验版未知 | 上传 SUCCESS，体验版 UNKNOWN', self.evidence)

if __name__ == '__main__':
    unittest.main()
