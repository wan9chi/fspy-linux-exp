// B10 impact check: 8 Java threads allocate linked lists (HotSpot GC safepoints, JIT signal handlers).
public class JStress {
  static final class N { final N next; final long v; N(N n, long v) { this.next = n; this.v = v; } }
  public static void main(String[] a) throws Exception {
    int T = 8; long[] s = new long[T]; Thread[] th = new Thread[T];
    for (int t = 0; t < T; t++) {
      final int id = t;
      th[t] = new Thread(() -> {
        for (int r = 0; r < 100; r++) {
          N h = null;
          for (int i = 0; i < 20000; i++) h = new N(h, i ^ id);
          long x = 0;
          for (N n = h; n != null; n = n.next) x += n.v;
          s[id] += x;
        }
      });
      th[t].start();
    }
    for (Thread x : th) x.join();
    long tot = 0; for (long x : s) tot += x;
    System.out.println("checksum=" + tot);
  }
}
