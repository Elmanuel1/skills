import io
import unittest
from contextlib import redirect_stdout
from subprocess import CompletedProcess
from unittest import mock

import stack_check


def pull(number, base="main"):
    return {"number": number, "head": {"label": f"org:b{number}", "sha": f"sha{number}"}, "base": {"label": f"org:{base}", "ref": base, "repo": {"default_branch": "main"}}}


class StackCheck(unittest.TestCase):

    def stack(self, number, open_pulls, merged=(), merged_into="main", **commits):
        def commits_of(n):
            return set(commits.get(f"c{n}", [f"sha{n}"]))
        # GitHub also lists pull requests that are closed, and ones that have the commit from below their base.
        return stack_check.stack(number, open_pulls, commits_of, lambda sha: [{"number": 0, "merged_at": "2026-12-25" if sha in merged else None, "base": pull(0, merged_into)["base"]}, *open_pulls])

    def test_a_pull_request_on_main_is_a_stack_of_one(self):
        self.assertEqual([1], self.stack(1, [pull(1), pull(2)]))

    def test_base_branches_are_followed_down(self):
        self.assertEqual([1, 2, 3], self.stack(3, [pull(1), pull(2, "b1"), pull(3, "b2"), pull(4, "b3")]))

    def test_a_stack_whose_pull_requests_all_target_main_is_found_from_the_commits(self):
        self.assertEqual([1, 2, 3], self.stack(3, [pull(1), pull(2), pull(3)], c3=["sha1", "sha2", "sha3"], c2=["sha1", "sha2"]))

    def test_a_lower_pull_request_with_a_newer_commit_is_still_found(self):
        carried = {"c1": ["sha1", "new1"], "c2": ["sha1", "sha2", "new2"], "c3": ["sha1", "sha2", "sha3"], "c4": ["sha1", "sha2", "sha3", "sha4"]}
        self.assertEqual([1, 2, 3, 4], self.stack(4, [pull(1), pull(2), pull(3), pull(4)], **carried))

    def test_siblings_that_carry_the_same_lower_pull_request_do_not_count(self):
        self.assertEqual([1, 3], self.stack(3, [pull(1), pull(2), pull(3)], c1=["sha1", "new1"], c2=["sha1", "sha2"], c3=["sha1", "sha3"]))

    def test_an_older_pull_request_above_or_beside_does_not_take_the_commit(self):
        # 2 is the older one, but it stands on 3. So does 4.
        self.assertEqual([1, 3, 4], self.stack(4, [pull(1), pull(2, "b3"), pull(3, "b1"), pull(4, "b3")]))
        self.assertEqual([3], self.stack(3, [pull(2), pull(3)], c2=["sha3", "sha2"]))
        self.assertEqual([2, 3], self.stack(2, [pull(2), pull(3)], c2=["sha3", "sha2"]))

    def test_a_pull_request_opened_from_main_is_not_below_the_ones_that_target_main(self):
        from_main = pull(1, "b9")
        from_main["head"]["label"] = "org:main"
        self.assertEqual([2, 3], self.stack(3, [from_main, pull(2), pull(3, "b2")]))

    def test_siblings_on_the_same_base_do_not_count(self):
        self.assertEqual([1, 3], self.stack(3, [pull(1), pull(2, "b1"), pull(3, "b1")]))

    def test_a_merged_lower_pull_request_does_not_count(self):
        self.assertEqual([2], self.stack(2, [pull(2)], c2=["sha1", "sha2"]))

    def test_siblings_left_on_a_merged_pull_request_do_not_count(self):
        self.assertEqual([3], self.stack(3, [pull(2), pull(3)], merged=["sha1"], c2=["sha1", "sha2"], c3=["sha1", "sha3"]))
        self.assertEqual([2, 3], self.stack(3, [pull(2), pull(3)], merged=["sha1"], c2=["sha1", "sha2"], c3=["sha1", "sha2", "sha3"]))

    def test_a_commit_merged_into_another_branch_still_counts(self):
        self.assertEqual([1, 2], self.stack(2, [pull(1), pull(2)], merged=["sha1"], merged_into="b9", c2=["sha1", "sha2"]))

    def test_two_pull_requests_with_the_same_commit_end(self):
        self.assertEqual([1, 2], self.stack(2, [pull(1), pull(2)], c1=["sha1", "sha2"], c2=["sha1", "sha2"]))

    def test_the_fourth_fails_and_the_third_passes(self):
        open_pulls = [pull(1), pull(2, "b1"), pull(3, "b2"), pull(4, "b3")]
        for number, code, text in [(3, 0, "Stack of 3: #1, #2, #3."), (4, 1, "4 open pull requests (#1, #2, #3, #4)")]:
            with mock.patch.object(stack_check, "pages", lambda path: open_pulls if "state=open" in path else []):
                with redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(code, stack_check.main("o/r", str(number)))
            self.assertIn(text, out.getvalue())

    def test_the_pages_are_joined(self):
        with mock.patch.object(stack_check.subprocess, "run", return_value=CompletedProcess([], 0, b"[[1, 2], [3]]")):
            self.assertEqual([1, 2, 3], stack_check.pages("x?"))


if __name__ == "__main__":
    unittest.main()
