import tempfile
import unittest
from pathlib import Path

from propagate_builder import (
    BUILDER_WORKFLOW,
    COPY_FILES,
    REQUIRED_LANES,
    REQUIRED_WORKFLOWS,
    PatcherError,
    parse_command,
    parse_targets,
    replace_final_build_job,
    synchronize_files,
    validate_profile,
)


FASTFILE = """
APP_IDENTIFIER = "com.#{TEAMID}.LoopFollow#{APP_SUFFIX}"
path = File.join(root, "LoopFollowDisplayNameConfig.xcconfig")
path: "#{GITHUB_WORKSPACE}/LoopFollow.xcodeproj"
scheme: "LoopFollow"
""" + "\n".join(f"lane :{lane} do" for lane in REQUIRED_LANES)

SOURCE_WORKFLOW = """name: 4. Build LoopFollow
env:
  UPSTREAM_REPO: loopandlearn/LoopFollow
jobs:
  check_status:
    runs-on: ubuntu-latest
  build:
    name: Master builder
    steps:
      - run: python3 Scripts/master_build.py
"""

TARGET_WORKFLOW = """name: 4. Build App
env:
  UPSTREAM_REPO: example/App
  APP_SETTING: keep-me
jobs:
  check_status:
    runs-on: ubuntu-latest
  build:
    name: Existing builder
    steps:
      - run: bundle exec fastlane old_build
"""


def make_profile(root, workflow_text):
    (root / "fastlane").mkdir(parents=True)
    (root / ".github/workflows").mkdir(parents=True)
    (root / "Scripts").mkdir()
    (root / "LoopFollow.xcodeproj").mkdir()
    (root / "fastlane/Fastfile").write_text(FASTFILE, encoding="utf-8")
    (root / "Gemfile").write_text("source 'https://rubygems.org'\n", encoding="utf-8")
    (root / "Gemfile.lock").write_text("GEM\n", encoding="utf-8")
    (root / BUILDER_WORKFLOW).write_text(workflow_text, encoding="utf-8")
    for workflow in REQUIRED_WORKFLOWS:
        path = root / workflow
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("on:\n  workflow_call:\n", encoding="utf-8")


class ParseTargetsTests(unittest.TestCase):
    def test_accepts_single_patch_command(self):
        self.assertEqual(parse_command(" patch:fx2-t1d/Loop_Follow "), "fx2-t1d/Loop_Follow")

    def test_rejects_malformed_or_multiple_patch_commands(self):
        for value in ("fx2-t1d/LoopFollow", "patch:fx2-t1d/LoopFollow\npatch:other/app", "patch:../app"):
            with self.subTest(value=value), self.assertRaises(PatcherError):
                parse_command(value)

    def test_accepts_unique_repository_lines(self):
        self.assertEqual(
            parse_targets("T1MFS/LoopFollow_Second\n\n# ignored\nT1MFS/LoopFollow_Third"),
            ["T1MFS/LoopFollow_Second", "T1MFS/LoopFollow_Third"],
        )

    def test_rejects_invalid_or_duplicate_repositories(self):
        with self.assertRaises(PatcherError):
            parse_targets("not-a-repository")
        with self.assertRaises(PatcherError):
            parse_targets("T1MFS/LoopFollow\n t1mfs/loopfollow")


class ProfileTests(unittest.TestCase):
    def test_accepts_matching_profile_and_support_workflows(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_profile(root, TARGET_WORKFLOW)
            self.assertEqual(validate_profile(root), [])

    def test_rejects_fastfile_with_different_lane(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_profile(root, TARGET_WORKFLOW)
            fastfile = root / "fastlane/Fastfile"
            fastfile.write_text(FASTFILE.replace("lane :build_LoopFollow do", "lane :build_other do"))
            self.assertTrue(any("lane :build_LoopFollow" in issue for issue in validate_profile(root)))

    def test_replaces_only_final_build_job(self):
        result = replace_final_build_job(TARGET_WORKFLOW, SOURCE_WORKFLOW)
        self.assertIn("UPSTREAM_REPO: example/App", result)
        self.assertIn("APP_SETTING: keep-me", result)
        self.assertIn("name: Master builder", result)
        self.assertNotIn("fastlane old_build", result)

    def test_rejects_non_final_build_job(self):
        target = TARGET_WORKFLOW + "  after_build:\n    runs-on: ubuntu-latest\n"
        with self.assertRaises(PatcherError):
            replace_final_build_job(target, SOURCE_WORKFLOW)

    def test_sync_copies_builder_and_preserves_app_workflow_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            target = root / "target"
            source.mkdir()
            target.mkdir()
            make_profile(source, SOURCE_WORKFLOW)
            make_profile(target, TARGET_WORKFLOW)
            for path in COPY_FILES:
                source_file = source / path
                source_file.parent.mkdir(parents=True, exist_ok=True)
                source_file.write_text(f"source: {path}\n", encoding="utf-8")

            synchronize_files(source, target)

            for path in COPY_FILES:
                self.assertEqual((target / path).read_text(), f"source: {path}\n")
            workflow = (target / BUILDER_WORKFLOW).read_text()
            self.assertIn("UPSTREAM_REPO: example/App", workflow)
            self.assertIn("name: Master builder", workflow)


if __name__ == "__main__":
    unittest.main()
