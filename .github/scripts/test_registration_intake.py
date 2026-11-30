import hashlib
import unittest
from unittest.mock import patch

from registration_intake import check_owner, registration_request, review_registration

URL = "https://github.com/Alice/greeting"
REQUEST = (
    '{github_owner_id: 20, github_repository_id: 70, package_id: "@alice/greeting", '
    f'registry_id: simple.official, repository: "{URL}", '
    "schema: simple-registry-github-registration/1}\n"
).encode("ascii")
REPOSITORY = {
    "id": 70, "html_url": URL, "visibility": "public",
    "owner": {"id": 20, "type": "User", "login": "Alice"},
}


def file_entry(content=REQUEST):
    return {
        "filename": "submissions/" + hashlib.sha256(content).hexdigest() + ".sdn",
        "sha": hashlib.sha1(f"blob {len(content)}\0".encode() + content, usedforsecurity=False).hexdigest(),
        "patch": "@@ -0,0 +1 @@\n+" + content.decode("ascii").rstrip("\n"),
        "status": "added",
    }


class RegistrationIntakeTest(unittest.TestCase):
    def test_accepts_a_canonical_request_from_the_current_owner(self):
        check_owner(registration_request(file_entry()), 20, REPOSITORY)

    def test_rejects_unrelated_files_and_unbound_bytes(self):
        entry = file_entry()
        invalid = (
            dict(entry, filename=".github/workflows/registration-intake.yml"),
            dict(entry, status="modified"),
            dict(entry, filename=f"submissions/{'0' * 64}.sdn"),
            dict(entry, sha="0" * 40),
            file_entry(REQUEST.replace(b"registry_id:", b"identity_verified: true, registry_id:")),
        )
        for submission in invalid:
            with self.subTest(submission=submission), self.assertRaises(ValueError):
                registration_request(submission)

    def test_rejects_an_outsider_a_transfer_and_a_rename(self):
        request = registration_request(file_entry())
        renamed = dict(REPOSITORY, html_url="https://github.com/Alice/renamed")
        transferred = dict(REPOSITORY, owner={"id": 21, "type": "User", "login": "Alice"})
        for author, repository in ((21, REPOSITORY), (20, renamed), (20, transferred)):
            with self.subTest(author=author, repository=repository), self.assertRaises(ValueError):
                check_owner(request, author, repository)

    def test_rechecks_the_pull_request_revision_before_reporting_success(self):
        pull = {"number": 5, "state": "open", "base": {"ref": "main", "sha": "base"},
                "head": {"sha": "head"}, "changed_files": 1, "user": {"id": 20}}
        event = {"repository": {"full_name": "ormastes/simple_registry"}, "pull_request": pull}
        changed = dict(pull, head={"sha": "different"})
        with patch("registration_intake.github_get", side_effect=[pull, [file_entry()], REPOSITORY, changed]):
            with self.assertRaisesRegex(ValueError, "changed during review"):
                review_registration(event)

    def test_rejects_a_submission_mixed_with_governance_changes(self):
        pull = {"number": 5, "state": "open", "base": {"ref": "main", "sha": "base"},
                "head": {"sha": "head"}, "changed_files": 2, "user": {"id": 20}}
        event = {"repository": {"full_name": "ormastes/simple_registry"}, "pull_request": pull}
        files = [file_entry(), {"filename": "trust/administrators.sdn", "status": "modified"}]
        with patch("registration_intake.github_get", side_effect=[pull, files]):
            with self.assertRaisesRegex(ValueError, "exactly one submission"):
                review_registration(event)


if __name__ == "__main__":
    unittest.main()
