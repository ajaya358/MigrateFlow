# Frontend dependency security remediation

## Installed versions and dependency paths

| Dependency | Scope and path | Before | After |
| --- | --- | --- | --- |
| Next.js | Direct production dependency, `migrateflow → next` | 16.2.5 | 16.5.0 |
| PostCSS used by Next.js | Transitive production-tree dependency, `migrateflow → next → postcss` | 8.4.31 | 8.5.23 |
| Sharp | Transitive optional production dependency, `migrateflow → next → sharp` | 0.34.5 | 0.35.6 |
| ESLint configuration | Direct development dependency, `migrateflow → eslint-config-next` | 16.2.5 | 16.5.0 |

The newer Next.js release pins PostCSS 8.5.23 and declares Sharp `^0.35.6`. PostCSS 8.5.23 and Sharp 0.35.5 are the first versions above the latest reported affected ranges for those packages. The installed Sharp 0.35.6 comes from Next.js's supported dependency range. The separate PostCSS 8.5.34 used by the CSS tooling already fell outside the affected ranges and remained unchanged. Matching the ESLint configuration to Next.js kept the existing ESLint and TypeScript versions within their declared peer ranges. The lockfile was updated selectively without npm audit fix, dependency overrides, or a framework major upgrade.

Next.js runs the App Router production server. Sharp supports its image optimizer. MigrateFlow's brand icon is a bundled SVG rendered without optimization, and the app offers no user image-processing feature. PostCSS processes the application's controlled CSS during the build, and the nested version was also present in npm's production dependency tree. Both dependencies were updated through Next.js's supported release.

## Baseline advisories

Both the full and production-only audits reported one critical and two high **package findings**. Each package finding applies the highest advisory severity to a package, so it can represent several advisories. The table records the affected ranges reported by npm for the installed releases. The patched target for each advisory is the corresponding installed version in the table above.

| Package | Advisory | Severity | Affected range for the audited release line |
| --- | --- | --- | --- |
| next | [GHSA-6gpp-xcg3-4w24](https://github.com/advisories/GHSA-6gpp-xcg3-4w24) | high | `>=16.0.0 <16.2.11` |
| next | [GHSA-m99w-x7hq-7vfj](https://github.com/advisories/GHSA-m99w-x7hq-7vfj) | high | `>=16.0.0 <16.2.11` |
| next | [GHSA-89xv-2m56-2m9x](https://github.com/advisories/GHSA-89xv-2m56-2m9x) | high | `>=16.0.0 <16.2.11` |
| next | [GHSA-68g3-v927-f742](https://github.com/advisories/GHSA-68g3-v927-f742) | moderate | `>=16.0.0 <16.2.11` |
| next | [GHSA-4633-3j49-mh5q](https://github.com/advisories/GHSA-4633-3j49-mh5q) | moderate | `>=16.0.0 <16.2.11` |
| next | [GHSA-4c39-4ccg-62r3](https://github.com/advisories/GHSA-4c39-4ccg-62r3) | moderate | `>=16.0.0 <16.2.11` |
| next | [GHSA-p9j2-gv94-2wf4](https://github.com/advisories/GHSA-p9j2-gv94-2wf4) | high | `>=16.0.0 <16.2.11` |
| next | [GHSA-q8wf-6r8g-63ch](https://github.com/advisories/GHSA-q8wf-6r8g-63ch) | moderate | `>=16.0.0 <16.2.11` |
| next | [GHSA-955p-x3mx-jcvp](https://github.com/advisories/GHSA-955p-x3mx-jcvp) | moderate | `>=16.0.0 <16.2.11` |
| next | [GHSA-p293-qw3h-jr36](https://github.com/advisories/GHSA-p293-qw3h-jr36) | critical | `>=16.0.0 <16.3.3` |
| next | [GHSA-2xp9-vwfh-vxw4](https://github.com/advisories/GHSA-2xp9-vwfh-vxw4) | critical | `>=16.0.0 <16.3.3` |
| next | [GHSA-vcvr-r3jv-pc5j](https://github.com/advisories/GHSA-vcvr-r3jv-pc5j) | critical | `>=16.2.0 <16.3.6` |
| next | [GHSA-4jqv-mc3x-m676](https://github.com/advisories/GHSA-4jqv-mc3x-m676) | moderate | `>=16.0.0 <16.3.8` |
| next | [GHSA-39w2-rjm5-chcv](https://github.com/advisories/GHSA-39w2-rjm5-chcv) | low | `>=16.0.0 <16.3.8` |
| next | [GHSA-f87g-xv8r-7p7x](https://github.com/advisories/GHSA-f87g-xv8r-7p7x) | moderate | `>=16.0.0 <16.3.8` |
| next | [GHSA-mcj8-r9mp-w47p](https://github.com/advisories/GHSA-mcj8-r9mp-w47p) | moderate | `>=16.0.0 <16.3.8` |
| next | [GHSA-cjq9-62q9-8jv4](https://github.com/advisories/GHSA-cjq9-62q9-8jv4) | high | `>=16.0.0 <16.3.8` |
| next | [GHSA-2464-fhr4-w9xw](https://github.com/advisories/GHSA-2464-fhr4-w9xw) | critical | `>=16.0.0 <=16.4.0` |
| next | [GHSA-p3m5-59mp-jv5r](https://github.com/advisories/GHSA-p3m5-59mp-jv5r) | high | `>=16.0.0 <=16.4.0` |
| next | [GHSA-673q-mjm6-r5xr](https://github.com/advisories/GHSA-673q-mjm6-r5xr) | critical | `>=16.0.0 <=16.4.0` |
| next | [GHSA-26hh-7cqf-hhc6](https://github.com/advisories/GHSA-26hh-7cqf-hhc6) | high | `>=16.0.0 <16.2.6` |
| next | [GHSA-vc7v-qv4w-wrv8](https://github.com/advisories/GHSA-vc7v-qv4w-wrv8) | moderate | `>=16.2.0 <=16.4.4` |
| next | [GHSA-7qx7-33qx-rqx2](https://github.com/advisories/GHSA-7qx7-33qx-rqx2) | moderate | `>=16.0.0 <=16.4.4` |
| next | [GHSA-f3mh-rxg3-f5g2](https://github.com/advisories/GHSA-f3mh-rxg3-f5g2) | moderate | `>=16.0.0 <=16.4.4` |
| next | [GHSA-pc58-hwjq-p385](https://github.com/advisories/GHSA-pc58-hwjq-p385) | moderate | `>=16.0.0 <=16.4.4` |
| next | [GHSA-rhh4-g77r-r9qj](https://github.com/advisories/GHSA-rhh4-g77r-r9qj) | moderate | `>=16.0.0 <=16.4.4` |
| postcss | [GHSA-qx2v-qp2m-jg93](https://github.com/advisories/GHSA-qx2v-qp2m-jg93) | moderate | `<8.5.10` |
| postcss | [GHSA-6g55-p6wh-862q](https://github.com/advisories/GHSA-6g55-p6wh-862q) | high | `<=8.5.11` |
| postcss | [GHSA-fxqj-rqcc-2cmp](https://github.com/advisories/GHSA-fxqj-rqcc-2cmp) | moderate | `<=8.5.22` |
| postcss | [GHSA-r28c-9q8g-f849](https://github.com/advisories/GHSA-r28c-9q8g-f849) | high | `<=8.5.17` |
| sharp | [GHSA-f88m-g3jw-g9cj](https://github.com/advisories/GHSA-f88m-g3jw-g9cj) | high | `<0.35.0` |
| sharp | [GHSA-rgj7-g3m4-5g8c](https://github.com/advisories/GHSA-rgj7-g3m4-5g8c) | high | `<0.35.4` |
| sharp | [GHSA-wq5f-xc86-pv6w](https://github.com/advisories/GHSA-wq5f-xc86-pv6w) | high | `<0.35.5` |

## Audit comparison

| npm audit scope | Phase | Critical | High | Moderate | Low |
| --- | --- | ---: | ---: | ---: | ---: |
| All dependencies | Before | 1 | 2 | 0 | 0 |
| Production only | Before | 1 | 2 | 0 | 0 |
| All dependencies | After clean installation | 0 | 0 | 0 | 0 |
| Production only | After clean installation | 0 | 0 | 0 | 0 |

Both post-install audit commands exited 0. Sharp's native module also loaded successfully on the Windows verification host. npm audit checks known advisories for the npm dependency graph at the time of verification. The audit does not cover application behavior, OS packages, Python dependencies, or a deployed configuration.
