#!/bin/bash
# E5 on the arm runner: A1 and A4 Jest Next 16.4.6 (NEW3 x10, NEW2 x3, NEW1 x3, untracked x3)
G=$(cd "$(dirname "$0")" && pwd)
MODES="new3 new2 new1" bash $G/a1.sh
N3=10 N1=3 JEST15=0 NEXTBUILD=0 bash $G/a4.sh
