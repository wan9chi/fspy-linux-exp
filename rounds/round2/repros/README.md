VM-side scripts used on 2026-12-12 to confirm the B6 (#1106) and B4 (#1111-#1113) fixes.

They assume the VM layout of that day: `TMPDIR=/var/tmp/x`, Node at `~/node-v24.21.0-linux-arm64`, fspy-cli builds at
`~/exp/bin/fspy-cli-<branch>` (`new` = round 1's NEW1), and the Mac home mounted read-only (repro.sh compiles
`findings/B6-freed-altstack.c` from it; build.sh untars source snapshots from a worktree on the Mac). Adapt the paths
for round 2's own scratch dir and builds.

- repro.sh: B6 C repro, plus `exe`/`comm`/`cmdline` as a traced and an untracked observer see them.
- build.sh: builds fspy-cli per branch from source tarballs.
- b6jest.sh / b6jest20.sh: Jest `workerThreads` + `next/jest` + an SWC wasm plugin with Next 16.4.6 (Wasmtime); add
  `pages/index.js` (next/jest needs a pages or app dir). b6jest15.sh: the same with Next 15.5.29 (Wasmer); plugin
  `@swc/plugin-remove-console@9.0.0` is the one that matches Next 15's SWC.
- b6next-setup.sh / b6next-run.sh: `next build` with an SWC plugin. It crashes under NEW1 only when the build keeps
  running 10 s after a plugin thread goes idle: give one page about 12 s of static generation.
- b4pslist.sh: ps-list 9 looking up a child the script started.
