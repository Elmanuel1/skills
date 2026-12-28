import os
import subprocess
import tempfile
import unittest

from next_version import next_version


class NextVersion(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        self.git("init", "-q", "-b", "main")
        self.commit()

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
                       check=True, capture_output=True)

    def commit(self):
        self.git("commit", "-q", "--allow-empty", "-m", "x")

    def test_the_first_version(self):
        self.assertEqual("v1.0.0", next_version())

    def test_a_merge_gets_the_next_number_counted_as_a_number(self):
        for last, following in [("v1.0.9", "v1.0.10"), ("v1.0.10", "v1.0.11")]:
            with self.subTest(last=last):
                self.git("tag", last)
                self.commit()
                self.assertEqual(following, next_version())

    def test_a_merge_that_got_no_version_does_not_block_the_next(self):
        self.git("tag", "v1.0.0")
        self.commit()
        self.commit()
        self.assertEqual("v1.0.1", next_version())

    def test_a_commit_with_a_version_gets_no_second_one(self):
        self.git("tag", "v1.0.0")
        self.assertEqual("", next_version())

    def test_a_tag_that_is_not_a_version_is_ignored(self):
        self.git("tag", "v1")
        self.git("tag", "v9.9.9-test")
        self.assertEqual("v1.0.0", next_version())


if __name__ == "__main__":
    unittest.main()
