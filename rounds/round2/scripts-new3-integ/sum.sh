#!/bin/bash
# sum.sh DIR : compact view of integ-new3 results.txt files
for f in $(find "$1" -name results.txt | sort); do
  echo "#### ${f#$1/}"
  grep -E '^(RESULT (A12 [a-z0-9]+ noexec|A8 [a-z0-9]+ run|RACE|NESTED fspy|NESTED vpvp-[a-z0-9-]+ outer1|NESTED dry build|SECCOMP verdict|PATHS [a-z0-9-]+ (vp=|F1_)|B7|UNWRITABLE [a-z0-9-]+ (tmpdir1|rc)|UNWRITABLE fspy|SMOKE (verdict|versions))|NOTE)' "$f" \
   | sed -E 's/\{"message":"Failed_to_spawn_process","causes":\["underlying_os_error:_Permission_denied_\(os_error_13\)"\]\}/EACCES/g; s/inputs=.*//' | cut -c1-260
done
