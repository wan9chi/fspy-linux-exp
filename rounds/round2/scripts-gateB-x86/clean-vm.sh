#!/bin/sh
# removes gateB-x86's smoke-test scratch on the VM
exec "$HOME/code/fspy-linux-exp/bin/vm" 'rm -rf ~/exp/r2/tmp/gateB-x86 && echo cleaned'
