// B10 impact check: 16 goroutines allocate linked lists (GC + signal-based async preemption, SIGURG, SA_ONSTACK).
package main

import (
	"fmt"
	"runtime"
	"sync"
)

type node struct {
	next *node
	v    int
}

func main() {
	var wg sync.WaitGroup
	sums := make([]int, 16)
	for g := 0; g < 16; g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			for r := 0; r < 200; r++ {
				var h *node
				for i := 0; i < 2000; i++ {
					h = &node{h, i ^ g}
				}
				s := 0
				for n := h; n != nil; n = n.next {
					s += n.v
				}
				sums[g] += s
			}
		}(g)
	}
	wg.Wait()
	t := 0
	for _, s := range sums {
		t += s
	}
	fmt.Printf("checksum=%d gc=%v\n", t, runtime.NumGoroutine())
}
