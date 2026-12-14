#!/bin/bash
# VM: E1 follow-ups in order: N24 replacements for ENV_FAIL repos (3 with strace), then the Node-22 repos (2 with strace).
W=~/exp/r2/envs-ctr
nerdctl exec -e PLAN=/scripts/cases-plan-e1-repl.json -e STRACE_REPOS=Michael-Obele/svelte-motion,release-drafter/release-drafter,discordkit/discordkit \
  envs-ctr-e1-n24 sh /scripts/e1-cases-in.sh > $W/e1/w/cases-n24-repl.log 2>&1
echo "repl rc=$?" >> $W/e1/w/cases-n24-repl.log
nerdctl exec -e STRACE_REPOS=dineug/erd-editor,paperboytm/spool envs-ctr-e1-n22 sh /scripts/e1-cases-in.sh > $W/e1/w/cases-n22.log 2>&1
echo "n22 rc=$?" >> $W/e1/w/cases-n22.log
echo CHAIN-DONE >> $W/e1/w/cases-n22.log
