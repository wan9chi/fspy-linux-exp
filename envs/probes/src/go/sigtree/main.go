// Multi-process Go tool for the signal probes. usage: sigtree OUTDIR   (children: sigtree -child I OUTDIR)
// Parent: busy goroutines, 2 children with stdin pipes; writes OUTDIR/ready (child pids) once all are up, polls
// for OUTDIR/go, then tells children to finish, waits, writes OUTDIR/result.txt and exits 0.
// Child: writes child-I.ready, polls for go (writes child-I.out, exits 0); exits 3 on stdin EOF.
package main

import (
	"bufio"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"sort"
	"strings"
	"sync/atomic"
	"time"
)

func exists(p string) bool { _, err := os.Stat(p); return err == nil }

func child(i, dir string) {
	os.WriteFile(filepath.Join(dir, "child-"+i+".ready"), []byte(fmt.Sprint(os.Getpid())), 0o644)
	go func() {
		r := bufio.NewReader(os.Stdin)
		for {
			if _, err := r.ReadString('\n'); err != nil {
				os.Exit(3)
			}
		}
	}()
	for !exists(filepath.Join(dir, "go")) {
		time.Sleep(20 * time.Millisecond)
	}
	os.WriteFile(filepath.Join(dir, "child-"+i+".out"), []byte("child "+i+" done\n"), 0o644)
	os.Exit(0)
}

func main() {
	if len(os.Args) == 4 && os.Args[1] == "-child" {
		child(os.Args[2], os.Args[3])
		return
	}
	dir := os.Args[1]
	self, _ := os.Executable()
	var stop atomic.Bool
	for g := 0; g < 4; g++ {
		go func() {
			x := uint64(1)
			for !stop.Load() {
				for k := 0; k < 1_000_000; k++ {
					x = x*6364136223846793005 + 1
				}
				os.Stat(dir)
			}
		}()
	}
	var cmds []*exec.Cmd
	var pids []string
	var stdins []any // keep the pipes' write ends alive: children exit on EOF
	for i := 0; i < 2; i++ {
		c := exec.Command(self, "-child", fmt.Sprint(i), dir)
		w, _ := c.StdinPipe()
		stdins = append(stdins, w)
		if err := c.Start(); err != nil {
			panic(err)
		}
		cmds = append(cmds, c)
		pids = append(pids, fmt.Sprint(c.Process.Pid))
	}
	for i := 0; i < 2; i++ {
		for !exists(filepath.Join(dir, fmt.Sprintf("child-%d.ready", i))) {
			time.Sleep(10 * time.Millisecond)
		}
	}
	os.WriteFile(filepath.Join(dir, "ready.tmp"), []byte(strings.Join(pids, " ")+"\n"), 0o644)
	os.Rename(filepath.Join(dir, "ready.tmp"), filepath.Join(dir, "ready"))
	for !exists(filepath.Join(dir, "go")) {
		time.Sleep(20 * time.Millisecond)
	}
	var res []string
	for i, c := range cmds {
		err := c.Wait()
		res = append(res, fmt.Sprintf("child %d: %v", i, c.ProcessState.String()))
		_ = err
	}
	stop.Store(true)
	_ = stdins
	sort.Strings(res)
	os.WriteFile(filepath.Join(dir, "result.txt"), []byte(strings.Join(res, "\n")+"\n"), 0o644)
}
