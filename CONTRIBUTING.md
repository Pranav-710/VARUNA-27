# Contributing to VARUNA-27

`main` is the reviewed baseline. Create a short-lived branch for a focused change, then open a pull request when it has been tested. Suggested prefixes: `feature/ros2-`, `fix/arm-`, `feature/ai-`, `docs/wiring-`, `feature/pcb-`, `feature/iot-`.

```bash
git switch main
git pull
git switch -c fix/ros2-reset-entrypoint
# Edit and inspect only the intended files.
git status
git diff
git add <changed-files>
git commit -m "Fix serial reset entry point"
git push -u origin fix/ros2-reset-entrypoint
```

One commit should have one clear purpose. Describe the behavior before and after, list tests performed, note untested hardware and document any topic, pin, dependency or configuration change. Request a teammate's review before merging changes that affect motion or power. Do not commit build outputs, secrets, local logs or large capture files.

For work not yet represented in the repository, add the actual source when available; do not create empty or misleading firmware packages.
