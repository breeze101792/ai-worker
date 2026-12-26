# Traceability

## Requirement → test

| REQ | Tests | Status |
| --- | --- | --- |
| REQ-TEST-001 | T-0140; inspection: `tests/` imports stdlib only, fakes are `/bin/sh`, no socket, suite passes with networking off | covered |
| REQ-TEST-002 | T-0004 | covered |
| REQ-TEST-003 | T-0005, T-0006 | covered |
| REQ-TEST-004 | T-0020–T-0022, T-0030, T-0031, T-0034, T-0062, T-0063, T-0065, T-0069, T-0070–T-0074, T-0089–T-0091, T-0093, T-0094, T-0103, T-0105, T-0116, T-0130, T-0132 | covered |
| REQ-TEST-005 | T-0010, T-0015, T-0024, T-0033, T-0035, T-0036, T-0037, T-0045, T-0118 | covered |
| REQ-TEST-006 | T-0011–T-0014, T-0016–T-0018, T-0023, T-0032, T-0043, T-0046, T-0064, T-0080–T-0082, T-0084–T-0086, T-0104, T-0108, T-0109, T-0117, T-0119 | covered |
| REQ-TEST-007 | T-0007, T-0019, T-0023, T-0032, T-0044, T-0046, T-0087, T-0092, T-0100, T-0102, T-0119, T-0121, T-0131 | covered |
| REQ-TEST-008 | T-0061, T-0075 | covered |
| REQ-TEST-009 | T-0051, T-0056–T-0060, T-0067, T-0088 | covered |
| REQ-TEST-010 | T-0041, T-0042, T-0043 | covered |
| REQ-TEST-011 | T-0052–T-0055, T-0068, T-0076–T-0079, T-0095, T-0096 | covered |
| REQ-TEST-012 | T-0040 | covered |
| REQ-TEST-013 | T-0047 | covered |
| REQ-TEST-014 | T-0110–T-0115, T-0120, T-0121 | covered |
| REQ-TEST-015 | T-0048, T-0049, T-0050 | covered |
| REQ-TEST-016 | T-0140–T-0143 | covered |
| REQ-TEST-017 | T-0150 | covered (opt-in) |
| REQ-TEST-018 | inspection: diff touches `docs/` and `tests/` only | covered |
| REQ-TEST-019 | T-0008, T-0009 | covered |
| REQ-TEST-020 | T-0001, T-0002, T-0003 | covered |
| REQ-TEST-021 | T-0051, T-0066 | covered |
| REQ-TEST-022 | T-0004 | covered |
| REQ-UI-001 | T-0160 | covered |
| REQ-UI-002 | T-0161, T-0165 | covered |
| REQ-UI-003 | T-0162 | covered |
| REQ-UI-004 | T-0163, T-0171, T-0172 | covered |
| REQ-UI-005 | T-0164, T-0170 | covered |
| REQ-UI-006 | T-0166 | covered |
| REQ-UI-007 | T-0167 | covered |
| REQ-UI-008 | T-0168 | covered |
| REQ-UI-009 | T-0169 | covered |
| REQ-UI-010 | T-0180, T-0181 | covered |
| REQ-UI-011 | T-0182, T-0184, T-0185 | covered |
| REQ-UI-012 | T-0183 | covered |
| REQ-UI-013 | T-0181, T-0186, T-0187; inspection: strings and glyphs match `docs/ui/screens.md` | covered |
| REQ-UI-014 | T-0188, T-0189, T-0190, T-0191 | covered |
| REQ-UI-015 | T-0218, T-0219, T-0227 | covered |
| REQ-UI-016 | T-0220, T-0221 | covered |
| REQ-UI-017 | T-0222, T-0223, T-0224, T-0225, T-0227, T-0229 | covered |
| REQ-UI-018 | T-0226 | covered |
| REQ-UI-019 | T-0221, T-0228 | covered |
| REQ-UI-020 | T-0230 | covered |
| REQ-OVL-001 | T-0200, T-0202, T-0211, T-0217; inspection: `setup.sh` passes its resolved folder as `--custom-dir` on every render | covered |
| REQ-OVL-002 | T-0201, T-0203, T-0204 | covered |
| REQ-OVL-003 | T-0201, T-0205 | covered |
| REQ-OVL-004 | T-0206, T-0216 | covered |
| REQ-OVL-005 | T-0207, T-0208, T-0215 | covered |
| REQ-OVL-006 | T-0209 | covered |
| REQ-OVL-007 | T-0210, T-0213, T-0214 | covered |
| REQ-OVL-008 | T-0200, T-0201, T-0212 | covered |

No requirement is unverified.

## Test → requirement

| Tests | REQ |
| --- | --- |
| T-0001–T-0003 | REQ-TEST-020 |
| T-0004 | REQ-TEST-002, REQ-TEST-022 |
| T-0005, T-0006 | REQ-TEST-003 |
| T-0007 | REQ-TEST-007 |
| T-0008, T-0009 | REQ-TEST-019 |
| T-0010, T-0015 | REQ-TEST-005 |
| T-0011–T-0014, T-0016–T-0018 | REQ-TEST-006 |
| T-0019 | REQ-TEST-007 |
| T-0020–T-0022 | REQ-TEST-004 |
| T-0023 | REQ-TEST-006, REQ-TEST-007 |
| T-0024 | REQ-TEST-005 |
| T-0030, T-0031, T-0034 | REQ-TEST-004 |
| T-0032 | REQ-TEST-007 |
| T-0033, T-0035, T-0036, T-0037 | REQ-TEST-005 |
| T-0040 | REQ-TEST-012 |
| T-0041–T-0043 | REQ-TEST-010 |
| T-0044 | REQ-TEST-007 |
| T-0045 | REQ-TEST-005 |
| T-0046 | REQ-TEST-007 |
| T-0047 | REQ-TEST-013 |
| T-0048–T-0050 | REQ-TEST-015 |
| T-0051 | REQ-TEST-009, REQ-TEST-021 |
| T-0052–T-0055 | REQ-TEST-011 |
| T-0056–T-0060 | REQ-TEST-009 |
| T-0061 | REQ-TEST-008 |
| T-0062, T-0063, T-0065 | REQ-TEST-004 |
| T-0064 | REQ-TEST-006 |
| T-0066 | REQ-TEST-021 |
| T-0067 | REQ-TEST-009 |
| T-0068 | REQ-TEST-011 |
| T-0069 | REQ-TEST-004 |
| T-0070–T-0074 | REQ-TEST-004 |
| T-0075 | REQ-TEST-008 |
| T-0076–T-0079 | REQ-TEST-011 |
| T-0080–T-0082, T-0084–T-0086 | REQ-TEST-006 |
| T-0087 | REQ-TEST-007 |
| T-0088 | REQ-TEST-009 |
| T-0089–T-0091, T-0093, T-0094 | REQ-TEST-004 |
| T-0092 | REQ-TEST-007 |
| T-0095, T-0096 | REQ-TEST-011 |
| T-0100 | REQ-TEST-007 |
| T-0101 | REQ-TEST-005 |
| T-0102 | REQ-TEST-007 |
| T-0103, T-0105, T-0116 | REQ-TEST-004 |
| T-0104, T-0108, T-0109, T-0117 | REQ-TEST-006 |
| T-0106, T-0107 | REQ-TEST-005 |
| T-0110–T-0115 | REQ-TEST-014 |
| T-0118 | REQ-TEST-005 |
| T-0119 | REQ-TEST-006, REQ-TEST-007 |
| T-0120, T-0121 | REQ-TEST-014 |
| T-0130, T-0132 | REQ-TEST-004 |
| T-0131 | REQ-TEST-007 |
| T-0140–T-0143 | REQ-TEST-016 |
| T-0150 | REQ-TEST-017 |
| T-0160–T-0172 | REQ-UI-001 … REQ-UI-009, REQ-TEST-005 |
| T-0180–T-0187 | REQ-UI-010 … REQ-UI-013 |
| T-0188–T-0191 | REQ-UI-014 |
| T-0161 | REQ-TEST-004 |
| T-0218–T-0229 | REQ-UI-015 … REQ-UI-019 |
| T-0230 | REQ-UI-020 |
| T-0200 | REQ-OVL-001, REQ-OVL-008 |
| T-0201 | REQ-OVL-002, REQ-OVL-003, REQ-OVL-008 |
| T-0202 | REQ-OVL-001 |
| T-0203, T-0204 | REQ-OVL-002 |
| T-0205 | REQ-OVL-003 |
| T-0206, T-0216 | REQ-OVL-004 |
| T-0207, T-0208, T-0215 | REQ-OVL-005 |
| T-0209 | REQ-OVL-006 |
| T-0210, T-0213, T-0214 | REQ-OVL-007 |
| T-0211, T-0217 | REQ-OVL-001 |
| T-0212 | REQ-OVL-008 |

## Contract → test

| Contract clause | Test |
| --- | --- |
| IF-0001 grammar and selection | T-0010–T-0024 |
| IF-0001 `pull` | T-0030–T-0037 |
| IF-0001 `render` | T-0040–T-0069 |
| IF-0001 `link`, IF-0001a | T-0070–T-0082, T-0084–T-0096 |
| IF-0001 `list-groups` | T-0003, T-0092 |
| IF-0001 `sync` rewrites and helper lookup | T-0001, T-0118, T-0119 |
| IF-0001 `all` | T-0130–T-0132 |
| IF-0001 `ui`, `--print-plan`, bare entry | T-0160–T-0191 |
| IF-0002 render-configs modes and rules | T-0040–T-0069 |
| IF-0003 sync-agents | T-0002, T-0100–T-0121 |
| IF-0004a fake `ollama` | T-0030–T-0036, T-0130–T-0132 |
| IF-0004b fake `opencode` | T-0056–T-0060, T-0150 |
| IF-0005 overlay resolution, layout, link rules, hooks, Codex append | T-0200–T-0216 |
| IF-0006 remembered selection format, read, write | T-0218–T-0229 |
| Screen 1 `r` opens review; hint bar lists it | T-0230 |
