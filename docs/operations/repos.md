# Repositories and dependencies

None. The suite uses Python 3.11+ stdlib and the host's POSIX tools. There is no
package manifest, no lock file, and no submodule.

`tests/` lives in this repository and is copied into each sandbox only as part
of the working-tree snapshot, then excluded from the copy (`data-model.md`).
