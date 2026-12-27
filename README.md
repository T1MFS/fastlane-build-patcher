# Fastlane build patcher

This repository propagates the current master-builder fallback from
[`T1MFS/LoopFollow`](https://github.com/T1MFS/LoopFollow) to app repositories
that use the same LoopFollow Fastlane profile. It opens a pull request for
each target; it does not commit to an app's default branch.

## Supported profile

A target must use the LoopFollow app footprint: the `build_LoopFollow` Fastlane
lane, the `LoopFollow.xcodeproj` project and scheme, the matching release,
certificate and identifier lanes, and the reusable
`validate_secrets.yml`, `add_identifiers.yml`, and `create_certs.yml`
workflows. The target also needs its existing
`.github/workflows/build_LoopFollow.yml`, `Gemfile`, and `Gemfile.lock`.

The patcher checks those requirements before editing a repository. Apps with a
different Fastlane lane, project layout, or signing workflow are rejected
instead of receiving a likely-broken builder.

## What a pull request changes

- Updates `Scripts/master_build.py`, its tests, and
  `.github/workflows/master_build_worker.yml` from the current LoopFollow repo.
- Replaces only the final `build` job in
  `.github/workflows/build_LoopFollow.yml`.
- Preserves the target's Fastfile, upstream-sync settings, schedules, other
  workflow jobs, and credentials.

## Run it

Use **Actions → Propagate LoopFollow master builder → Run workflow** in this
repository. In the input field, enter `patch:owner/repository`, for example
`patch:fx2-t1d/LoopFollow`. The workflow uses the current default branch of
`T1MFS/LoopFollow` as its source. Incompatible targets are reported as errors;
compatible targets receive a pull request. If a patcher pull request is already
open for the target, the run reports it instead of creating a duplicate.

The workflow authenticates cross-repository clone, branch push, and pull
request operations with the `GH_PAT` repository secret. Configure that token
separately with access to the selected target repositories.
