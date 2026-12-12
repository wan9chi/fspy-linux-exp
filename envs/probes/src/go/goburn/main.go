// Many goroutines in tight loops without function calls, so the scheduler and GC need asynchronous preemption
// (SIGURG). A ticker goroutine and forced GCs need the busy goroutines preempted. Output is deterministic.
package main

import (
	"fmt"
	"os"
	"runtime"
	"strconv"
	"sync"
	"sync/atomic"
	"time"
)

func main() {
	n, iters := 256, uint64(150_000_000)
	if len(os.Args) > 1 {
		iters, _ = strconv.ParseUint(os.Args[1], 10, 64)
	}
	var wg sync.WaitGroup
	res := make([]uint64, n)
	var done atomic.Bool
	var ticks, gcs atomic.Int64
	go func() {
		t := time.NewTicker(5 * time.Millisecond)
		for range t.C {
			if done.Load() {
				return
			}
			ticks.Add(1)
		}
	}()
	go func() {
		for !done.Load() {
			runtime.GC()
			gcs.Add(1)
			time.Sleep(50 * time.Millisecond)
		}
	}()
	for i := 0; i < n; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			x := uint64(i) + 1
			for k := uint64(0); k < iters/uint64(n)*4; k++ {
				x = x*6364136223846793005 + 1442695040888963407
			}
			res[i] = x
		}(i)
	}
	wg.Wait()
	done.Store(true)
	var sum uint64
	for _, v := range res {
		sum ^= v
	}
	fmt.Printf("goburn sum=%x ticks_nonzero=%v gcs_nonzero=%v\n", sum, ticks.Load() > 0, gcs.Load() > 1)
}
