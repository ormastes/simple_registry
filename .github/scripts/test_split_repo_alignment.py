import shutil
import tempfile
import unittest
from pathlib import Path

from check_split_repo_alignment import EXPECTED_SPLIT_REPOS, validate_alignment

REPO_ROOT = Path(__file__).resolve().parents[2]


class SplitRepoAlignmentTests(unittest.TestCase):
    def test_repo_fixture_aligns_with_ormastes_namespace_and_pilot_order(self):
        entries = validate_alignment(REPO_ROOT, live=False)
        self.assertEqual(len(entries), 8)
        self.assertEqual(entries[0]["package_id"], "@ormastes/simple-payment")
        self.assertEqual(entries[0]["github_repository_id"], 1259246271)
        self.assertEqual({e["repo_name"] for e in entries}, set(EXPECTED_SPLIT_REPOS))
        compat_map = {e["repo_name"]: e["registration_regex_compatible"] for e in entries}
        self.assertTrue(compat_map["simple-payment"])
        self.assertFalse(compat_map["simple.nvim"])

    def test_live_check_succeeds_with_matching_mock_and_fails_on_drift(self):
        entries = validate_alignment(REPO_ROOT, live=False)
        by_name = {e["repo_name"]: e for e in entries}

        def matching_fetcher(resource):
            name = resource.removeprefix("repos/ormastes/")
            item = by_name[name]
            return {
                "id": item["github_repository_id"],
                "html_url": item["repository"],
                "visibility": "public",
                "owner": {"id": 2378857, "type": "User", "login": "ormastes"},
            }

        self.assertEqual(len(validate_alignment(REPO_ROOT, live=True, fetcher=matching_fetcher)), 8)

        def drifted_fetcher(resource):
            reply = matching_fetcher(resource)
            if resource.endswith("/simple-payment"):
                reply["owner"]["id"] = 999999
            return reply

        with self.assertRaisesRegex(ValueError, "live owner mismatch"):
            validate_alignment(REPO_ROOT, live=True, fetcher=drifted_fetcher)

    def test_rejects_public_install_enabled_or_owner_or_repo_id_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "reg"
            for rel in ("registry.sdn", "trust/administrators.sdn", "namespaces/ormastes.sdn", "fixtures/ormastes_split_repos.sdn"):
                dst = root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(REPO_ROOT / rel, dst)

            # 1. Flipping public_install_enabled: true must be rejected by this guard
            reg_path = root / "registry.sdn"
            orig_reg = reg_path.read_text(encoding="ascii")
            reg_path.write_text(orig_reg.replace("public_install_enabled: false", "public_install_enabled: true"), encoding="ascii")
            with self.assertRaisesRegex(ValueError, "public_install_enabled must remain false"):
                validate_alignment(root)
            reg_path.write_text(orig_reg, encoding="ascii")

            # 2. Owner ID mismatch against namespaces/ormastes.sdn
            fix_path = root / "fixtures/ormastes_split_repos.sdn"
            orig_fix = fix_path.read_text(encoding="ascii")
            fix_path.write_text(orig_fix.replace("github_owner_id: 2378857", "github_owner_id: 9999999", 1), encoding="ascii")
            with self.assertRaisesRegex(ValueError, "owner ID 9999999 != 2378857"):
                validate_alignment(root)

            # 3. Colliding github_repository_id with @ormastes/greeting (1477678732)
            fix_path.write_text(orig_fix.replace("github_repository_id: 1259246271", "github_repository_id: 1477678732"), encoding="ascii")
            with self.assertRaisesRegex(ValueError, "colliding github_repository_id"):
                validate_alignment(root)


if __name__ == "__main__":
    unittest.main()
