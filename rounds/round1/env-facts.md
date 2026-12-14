# Environments (collected 2026-12-11 ~19:28Z)

| | VM `rwo` (lima) | Codespace |
|---|---|---|
| arch | aarch64 | x86_64 (AMD EPYC 7763) |
| kernel | Linux 7.0.0-48-generic | Linux 6.8.0-1070-azure |
| distro | Ubuntu 26.04.1 LTS | Ubuntu 24.04.3 LTS (devcontainer) |
| glibc | 2.43 | 2.39 |
| CPUs / RAM | 8 / 11 GB (+8 GB swap) | 4 / 15 GB |
| lanes | l1 0-1, l2 2-3, l3 4-5 (driver/triage/P4 on 6-7) | c1 0-1, c2 2-3 |
| userns sysctl | apparmor_restrict_unprivileged_userns=0 for the run | already 0 |
| Node | 20.20.2, 22.24.0, 24.24.0 (default 24) | same |
| NEW | fspy-cli + vt from e6699521 (release) | same, built in the codespace |
| BASE | fspy-cli + vt from 1e28c757 (release) | same |
