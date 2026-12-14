cd ~/exp/r2/results/Moltenship__time/c2-a11y/
for m in untracked main new1 new2 untracked_r new2_r new1_r; do
  t=$(cat $m.time | tr '\n' ' ')
  pos=$(sed 's/\x1b\[[0-9;]*m//g' $m.out | grep -E '^\s*(✓|❯|×|↓)\s.*\.a11y\.tsx|^ (✓|❯) ' | grep -n 'overlap-layout' | head -1 | cut -d: -f1)
  tot=$(sed 's/\x1b\[[0-9;]*m//g' $m.out | grep -cE '^\s*(✓|❯)\s+\S+.*\.(tsx|ts)')
  summ=$(sed 's/\x1b\[[0-9;]*m//g' $m.out | grep -E '^\s+Tests\s' | head -1)
  echo "$m time=[$t] overlap_pos=$pos/$tot $summ"
done
