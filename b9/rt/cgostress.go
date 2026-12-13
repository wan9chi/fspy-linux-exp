// B10 impact check, cgo: C threads (created by pthread_create in C, no Go-set altstack at first) call into Go,
// which allocates; GC and async preemption signals are delivered with Go's SA_ONSTACK handlers.
package main

/*
#include <pthread.h>
extern void goWork(int);
static void *tramp(void *a) { goWork((int)(long)a); return 0; }
static void runC(int n) {
  pthread_t t[8];
  for (long i = 0; i < n; i++) pthread_create(&t[i], 0, tramp, (void *)i);
  for (int i = 0; i < n; i++) pthread_join(t[i], 0);
}
*/
import "C"
import (
	"fmt"
	"sync/atomic"
)

type node struct {
	next *node
	v    int
}

var total int64

//export goWork
func goWork(g C.int) {
	s := 0
	for r := 0; r < 200; r++ {
		var h *node
		for i := 0; i < 2000; i++ {
			h = &node{h, i ^ int(g)}
		}
		for n := h; n != nil; n = n.next {
			s += n.v
		}
	}
	atomic.AddInt64(&total, int64(s))
}

func main() {
	C.runC(8)
	fmt.Printf("checksum=%d\n", total)
}
