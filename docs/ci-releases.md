# CI, Binaries, and Releases

## What CI does

The existing CI workflow:

- runs lint and tests
- builds one-file executables with PyInstaller on Linux and Windows
- uploads build artifacts in each run
- publishes release assets on tags like `v0.1.0`

Published release files:

- `hawkbit-linux-x86_64`
- `hawkbit-windows-x86_64.exe`

## Local binary build

```bash
make build-binary
./dist/hawkbit --help
```
