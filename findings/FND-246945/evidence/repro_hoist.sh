#!/bin/sh
# Offline reproducer for GCC target-independent RTL loop2_invariant hoisting of
# the non-volatile inline assembly in code/small/c/cpu.c:13.
#
# Models the exact control flow of fastp_cpu() (code/small/c/cpu.c L11-20) with
# external getauxval/prctl stubs (returning HWCAP=0, i.e. HWCAP_CPUID clear)
# and a trapping proxy instruction ("ud2 # %0" on x86-64; "mrs %0, midr_el1" on
# AArch64 when built with an AArch64 compiler) with identical constraints
# ("=r"(midr)) and no input operands.
set -u

CC="${CC:-gcc}"
TMPDIR="$(mktemp -d)"
trap 'rm -rf "$TMPDIR"' EXIT

cat << 'EOF' > "$TMPDIR/libc_stub.c"
unsigned long my_getauxval(unsigned long k) { (void)k; return 0; }
int my_prctl(int o, unsigned long a, unsigned long b, unsigned long c, unsigned long d) {
  (void)o; (void)a; (void)b; (void)c; (void)d; return -1;
}
int init_curve_stub(int bits, unsigned cpu) { return bits + (int)cpu; }
EOF

cat << 'EOF' > "$TMPDIR/cpu_novol.c"
extern unsigned long my_getauxval(unsigned long);
extern int my_prctl(int, unsigned long, unsigned long, unsigned long, unsigned long);

unsigned fastp_cpu(void) {
  unsigned long hw = my_getauxval(16), midr = 0;
  if (hw >> 11 & 1) __asm__("ud2 # %0" : "=r"(midr));
  midr &= 0xff00fff0;
  int v2 = midr == 0x4100d4f0 && (my_prctl(51, 0l, 0l, 0l, 0l) & 65535) == 16, n3 = midr == 0x4100d8e0;
  int v1 = midr == 0x4100d400;
  return (v1 | v2 | n3) * 65536 | (v1 | v2) * 262144 | 4
      | (hw >> 24 & 1) * (8 | 256) | (hw >> 29 & 1) * 16
      | (hw >> 22 & my_getauxval(26) >> 1 & 1) * 2048;
}
EOF

cat << 'EOF' > "$TMPDIR/cpu_vol.c"
extern unsigned long my_getauxval(unsigned long);
extern int my_prctl(int, unsigned long, unsigned long, unsigned long, unsigned long);

unsigned fastp_cpu(void) {
  unsigned long hw = my_getauxval(16), midr = 0;
  if (hw >> 11 & 1) __asm__ volatile("ud2 # %0" : "=r"(midr));
  midr &= 0xff00fff0;
  int v2 = midr == 0x4100d4f0 && (my_prctl(51, 0l, 0l, 0l, 0l) & 65535) == 16, n3 = midr == 0x4100d8e0;
  int v1 = midr == 0x4100d400;
  return (v1 | v2 | n3) * 65536 | (v1 | v2) * 262144 | 4
      | (hw >> 24 & 1) * (8 | 256) | (hw >> 29 & 1) * 16
      | (hw >> 22 & my_getauxval(26) >> 1 & 1) * 2048;
}
EOF

cat << 'EOF' > "$TMPDIR/main.c"
#include <stdio.h>
unsigned fastp_cpu(void);
int init_curve_stub(int bits, unsigned cpu);

int main(int argc, char **argv) {
  (void)argv;
  int sizes[2] = {384, 521};
  int n = argc > 0 ? 2 : 0;
  int res = 0;
  for (int i = 0; i < n; i++) {
    res += init_curve_stub(sizes[i], fastp_cpu());
  }
  printf("ok:%d\n", res);
  return 0;
}
EOF

"$CC" -O2 -c "$TMPDIR/libc_stub.c" -o "$TMPDIR/libc_stub.o"

run_case() {
  label="$1"
  src="$2"
  flags="$3"
  "$CC" $flags -c "$TMPDIR/$src" -o "$TMPDIR/cpu.o"
  "$CC" $flags -c "$TMPDIR/main.c" -o "$TMPDIR/main.o"
  "$CC" $flags "$TMPDIR/cpu.o" "$TMPDIR/main.o" "$TMPDIR/libc_stub.o" -o "$TMPDIR/prog"
  out="$("$TMPDIR/prog" 2>/dev/null)"
  rc=$?
  printf "%-42s exit=%d %s\n" "$label" "$rc" "$out"
}

run_case "no-volatile  -O2 -flto"                     cpu_novol.c "-O2 -flto"
run_case "no-volatile  -O3 -flto"                     cpu_novol.c "-O3 -flto"
run_case "no-volatile  -O2 -flto -fno-move-loop-inv"  cpu_novol.c "-O2 -flto -fno-move-loop-invariants"
run_case "volatile     -O2 -flto"                     cpu_vol.c   "-O2 -flto"
run_case "volatile     -O3 -flto"                     cpu_vol.c   "-O3 -flto"
