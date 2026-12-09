# Meltdown & Spectre: A Hands-On Investigation

**Computer Architecture — Side-Channel Attacks on Speculative/Out-of-Order Execution**

This report documents an authorized, educational reproduction of two academic
proof-of-concept CPU attacks on a single bare-metal machine. Both PoCs read
memory *within this machine only*; nothing was pointed at any network, host, or
other system.

- **Meltdown** (CVE-2017-5754) — reads kernel memory across the user/kernel boundary.
  PoC: <https://github.com/isec-tugraz/meltdown>
- **Spectre v1** (CVE-2017-5753, Bounds Check Bypass) — reads memory past a bounds
  check *within* a process. PoC: <https://github.com/flxwu/spectre-attack-demo>

---

## Abstract

Both attacks exploit the same flaw — the CPU speculatively executes instructions
before a check resolves, and although it rolls back the *architectural* state, the
*cache* footprint survives and is read out with a Flush+Reload timing channel.
This project reproduced both on a bare-metal Intel **Core i5-8265U** (Whiskey
Lake) running Ubuntu 24.04 (kernel 6.11), and the two attacks landed on opposite
sides of the hardware-fix timeline:

- **Spectre v1 — reproduced successfully.** Built at `-O0` (the `-O2` build leaked
  nothing, apparently because the optimizer removed the gadget), the PoC read
  out-of-bounds memory across a bounds check via pure speculation, recovering 16 of
  the 34 bytes of `This is some sample sensitive data` in the logged single pass
  (enough to read *some*, *sample*, *sensitive*) — a partial but unambiguous leak.
- **Meltdown — did not leak; blocked in hardware.** The CPU advertises `RDCL_NO`
  in `IA32_ARCH_CAPABILITIES` (kernel: `meltdown: Not affected`), the in-silicon
  fix introduced with Whiskey Lake. The `./kaslr` demo printed an apparent success
  banner, but verification exposed it as noise: re-runs reported **different**
  direct-map "offsets" (`0xffff905c…` vs `0xffff8f22…`, impossible for a real
  per-boot KASLR base), and `./reliability` — which writes a fresh random secret
  each iteration — scored **≈0%** (0.00–0.38%, i.e. ≤ 1/256 random chance).

**Conclusion.** The machine cleanly separates the two eras: Meltdown is closed by
*hardware* and could not be reproduced here, whereas Spectre v1 — for which no
general hardware fix exists — was reproduced. This negative Meltdown result, with
its correct hardware explanation and a verification step that caught a false
positive, is a valid and complete outcome. Full methodology, logs, screenshots,
and a discussion of software and hardware mitigations follow.

---

## 0. Test Environment

| Item | Value |
|---|---|
| CPU | Intel® Core™ **i5-8265U** @ 1.60 GHz |
| Microarchitecture | **Whiskey Lake-U** (launched Q3 2018) |
| Marketing generation | "8th generation" |
| Intel TSX (`rtm`/`hle`) | **Absent** |
| Relevant flags | `rdtscp`, `clflush`, `clflushopt`, `ibrs_enhanced`, `md_clear`, `flush_l1d`, `arch_capabilities` |
| Kernel | `6.11.0-29-generic` |
| OS | Ubuntu 24.04.1 LTS |
| Machine type | Bare-metal laptop (not a VM) |

```
=== CPU model + flags ===
Model name:    Intel(R) Core(TM) i5-8265U CPU @ 1.60GHz
Flags:         ... rdtscp ... clflush ... aes ... ssbd ibrs ibpb stibp ibrs_enhanced ...
               ... smap clflushopt ... md_clear flush_l1d arch_capabilities
=== Kernel ===   6.11.0-29-generic
=== OS ===       Ubuntu 24.04.1 LTS
```

### Why the CPU generation matters

Meltdown (CVE-2017-5754) was fixed **in silicon** starting with Intel's
Whiskey Lake / Coffee Lake-Refresh stepping in late 2018. Although the i5-8265U
is *branded* "8th generation," it is a **Whiskey Lake** part — i.e. it is on the
**fixed** side of that line. Such CPUs expose the `RDCL_NO`
("Rogue Data Cache Load — Not affected") bit in the `IA32_ARCH_CAPABILITIES`
MSR, telling the OS the CPU is immune to Meltdown. The presence of
`arch_capabilities` in the flag list (and the kernel's own verdict in §1) is
consistent with this.

**Consequence, decided up front:** Meltdown is expected to **fail** on this
machine, and that failure is a *hardware fix*, not a configuration accident.
There is also **no Intel TSX** here, so the most reliable Meltdown variant
(TSX-based fault suppression) is unavailable; the PoC must fall back to a
signal-handler approach.

---

## 1. Baseline Vulnerability Check

Kernel's own per-vulnerability verdict (`/sys/devices/system/cpu/vulnerabilities/*`):

```
l1tf:                Not affected
itlb_multihit:       KVM: Mitigation: VMX disabled
mmio_stale_data:     Mitigation: Clear CPU buffers; SMT vulnerable
mds:                 Not affected
meltdown:            Not affected          <-- hardware fix (RDCL_NO)
spec_rstack_overflow:Not affected
spectre_v1:          Mitigation: usercopy/swapgs barriers and __user pointer sanitization
srbds:               Mitigation: Microcode
spectre_v2:          Mitigation: Enhanced / Automatic IBRS; IBPB: conditional; RSB filling; ...
spec_store_bypass:   Mitigation: Speculative Store Bypass disabled via prctl
reg_file_data_sampling: Not affected
gather_data_sampling:Mitigation: Microcode
tsx_async_abort:     Not affected
retbleed:            Mitigation: Enhanced IBRS
```

Two lines drive the whole experiment:

- **`meltdown: Not affected`** — the CPU reports `RDCL_NO`; the kernel does not
  even load the KPTI software mitigation because the silicon is immune. We
  therefore expect the Meltdown kernel-read PoC to leak nothing.
- **`spectre_v1: Mitigation: ...`** — the *kernel* is mitigated, but those
  mitigations (`__user` pointer sanitization, barriers) only harden kernel code
  paths. They do **not** instrument arbitrary user-space code, so a user-space
  Spectre-v1 PoC that mistrains its *own* branch is expected to still work.

### `spectre-meltdown-checker` (speed47), per-CVE

Run as root with the standard community checker (v26.36). Key lines:

```
CVE-2017-5753: OK (Mitigation: usercopy/swapgs barriers and __user pointer sanitization)   # Spectre v1
CVE-2017-5715: OK (Mitigation: Enhanced / Automatic IBRS; IBPB: conditional; RSB filling)  # Spectre v2
CVE-2017-5754: OK (your CPU vendor reported your CPU model as not affected)                # Meltdown  <-- RDCL_NO
CVE-2018-3639: OK (Mitigation: Speculative Store Bypass disabled via prctl)                 # Spectre v4
CVE-2018-3615/3620/3646: OK (your CPU vendor reported your CPU model as not affected)       # L1TF/Foreshadow
CVE-2018-12126/12127/12130, CVE-2019-11091: OK (not affected)                               # MDS family
CVE-2022-21123/21125/21166: OK (microcode + kernel up to date, mitigation enabled)          # MMIO stale data
CVE-2022-40982: OK (Mitigation: Microcode)                                                  # GDS (Downfall)
CVE-2024-28956: VULN (Your kernel doesn't support ITS mitigation)                           # ITS (see note)
```

The checker's Meltdown verdict — *"your CPU vendor reported your CPU model as not
affected"* — is the vendor's own `RDCL_NO` claim read out of `IA32_ARCH_CAPABILITIES`,
matching the kernel's `meltdown: Not affected`. (One unrelated item, CVE-2024-28956
"Indirect Target Selection," shows `VULN` only because this kernel lacks that
newer mitigation; it is outside the scope of this Meltdown/Spectre experiment.)

Full output: `logs/01_spectre-meltdown-checker.txt`.

![Kernel per-vulnerability status, showing meltdown: Not affected](screenshots/01_vulnerabilities.png)
*Figure 1 — `/sys/devices/system/cpu/vulnerabilities/*`: `meltdown: Not affected`, `spectre_v1: Mitigation`.*

---

## 2. How the Attacks Work

Both attacks exploit the same architectural blind spot and read the result the
same way. They differ only in *which* boundary the speculative read crosses.

### 2.1 The common ingredients

**Out-of-order / speculative execution.** To keep its pipeline full, the CPU
executes instructions *ahead* of knowing whether they should run — past an
unresolved branch, or before a permission check has finished. If the guess is
wrong (or the access was illegal), the CPU **rolls back the architectural
state**: registers and memory look as if nothing happened. The programmer never
sees these "transient" instructions' results.

**The leak: microarchitectural state is *not* rolled back.** Transient
instructions can still change the **cache**. If a transient instruction loads
`array[secret * 4096]`, then exactly one cache line of `array` becomes cached —
the one whose index encodes `secret`. The rollback erases the register that held
`secret`, but the cache footprint survives.

**Flush+Reload — turning cache state into data.** The attacker:
1. **Flushes** a probe array from the cache (`clflush`), one line per possible
   byte value (256 lines, spaced a page apart to defeat the prefetcher).
2. Triggers the victim/transient access, which caches exactly one line.
3. **Reloads** every line, timing each with `rdtscp`. The one line that is fast
   (a cache *hit*, below the measured threshold) reveals the secret byte.

Repeating per byte offset reconstructs a secret string one character at a time.

### 2.2 Meltdown (CVE-2017-5754)

Meltdown targets the **user ↔ kernel boundary**. On affected Intel CPUs, a load
from a kernel address issued from user mode would fault — but the permission
check and the data fetch happen in parallel, and for a brief window the fetched
kernel byte is forwarded to *dependent* transient instructions **before** the
fault is delivered. The attacker dereferences the kernel byte into the probe
array in that window, then lets the fault be handled (via a signal handler, or
suppressed entirely inside an Intel TSX transaction). Flush+Reload then recovers
the kernel byte. Because essentially all physical memory is mapped in the
kernel's direct-physical map, this let an unprivileged process read arbitrary
system memory. **KPTI (Kernel Page-Table Isolation)** was the software fix:
unmap the kernel from user page tables so there is nothing to speculatively
read.

### 2.3 Spectre variant 1 (CVE-2017-5753, Bounds-Check Bypass)

Spectre stays **inside one process / privilege level** and abuses *branch
prediction*. The gadget:

```c
if (x < array1_size)                 // bounds check
    y = array2[array1[x] * 512];     // in-bounds accesses only... in theory
```

The attacker first calls the gadget many times with **in-bounds** `x` to *train*
the branch predictor to assume "taken." Then it calls it with a malicious,
**out-of-bounds** `x` while `array1_size` is uncached (so the check is slow to
resolve). The CPU, predicting "taken," speculatively runs the body with the
out-of-bounds `x`, reads `array1[x]` (a secret byte anywhere in the address
space) and leaks it into `array2` via the cache — before the bounds check
resolves and squashes the work. Flush+Reload reads it back. Spectre v1 does not
cross a privilege boundary, which is exactly why generic OS/CPU mitigations are
so hard: the vulnerable code is ordinary application code.

---

## 3. Experiment & Results

### 3.1 Spectre v1 — `flxwu/spectre-attack-demo`  ✅ WORKED

Needs no root and no boot flags. The secret in *this* fork is the string
`"This is some sample sensitive data"` (not the "Squeamish Ossifrage" string
from Kocher's original — the fork changed it). Success = recovering those bytes.

**Build at `-O2` → leaked nothing.**

```
gcc -std=c99 -O2 spectre.c -o spectre
./spectre
Reading at malicious_x = 0xffffffffffffe0a8... Success: 0x00='?' score=5 ...
Reading at malicious_x = 0xffffffffffffe0a9... Success: 0x00='?' score=0
... (every byte 0x00/0xFF, all non-printable) ...
```

**Troubleshooting:** the likely cause is that at `-O2` the compiler
reorders/eliminates the dependent load relative to the bounds check, so the
transient window that leaks data no longer forms — a commonly reported quirk of
this PoC. I did not disassemble the binaries to confirm which optimization is
responsible; empirically `-O0` reproduces the leak on every run and `-O2` does not.
Rebuilding at **`-O0`** preserves the gadget shape.

**Build at `-O0` → secret recovered.**

```
gcc -std=c99 -O0 spectre.c -o spectre_O0
./spectre_O0
Reading at malicious_x = 0xffffffffffffdfc8... Unclear: 0x54='T' score=123 (second best: 0x00 score=117)
Reading at malicious_x = 0xffffffffffffdfcf... Success: 0x20=' ' score=4
Reading at malicious_x = 0xffffffffffffdfd0... Success: 0x73='s' score=1
Reading at malicious_x = 0xffffffffffffdfd2... Success: 0x6D='m' score=2
Reading at malicious_x = 0xffffffffffffdfd3... Success: 0x65='e' score=4
Reading at malicious_x = 0xffffffffffffdfdd... Success: 0x65='e' score=2
Reading at malicious_x = 0xffffffffffffdfde... Success: 0x6E='n' score=2
Reading at malicious_x = 0xffffffffffffdfdf... Success: 0x73='s' score=2
Reading at malicious_x = 0xffffffffffffdfe0... Success: 0x69='i' score=2
...
```

Reconstructed top-guess byte stream (100 bytes; `.` = low/no leak):

```
T...... s.me ..mp.e .ensiu..e ..u.......T.is .. ..
```

This is a **partial** recovery: in this logged single-pass run the top guess
matched the known plaintext for **16 of the 34 secret bytes**. Byte 0 leaks as
`'T'` with the top score (123, though its second-best `0x00` at 117 is close).
Reading across the high-confidence hits recovers recognizable fragments — `some`,
`..mp.e` → *sample*, `.ensi..e` → *sensitive* — of the known secret `"This is
some sample sensitive data"`, but not the whole string. The gaps are expected for
a single pass of this timing side channel, and more iterations sharpen it (the
separate run in Figure 2 recovers a longer clean stretch). Even at 16/34 this is a
clear positive: **a bounds check was bypassed and out-of-bounds memory was read
via pure speculation** — the result that matters. I am not claiming full recovery,
only the bytes the channel actually returned.

![Spectre -O0 run partially recovering the secret string](screenshots/02_spectre_success.png)
*Figure 2 — Spectre v1 at `-O0` (a separate, cleaner run than the 16/34 logged one): the top guesses spell out a long clean stretch of the secret (`…i`,`s`,` `,`o`,`m`,` `,`s`,`a`,`m`,`p`,`l`,`e`,` `,`s`,`?`,`n`,`s`,`i`,`t`,`i`,`v`…), i.e. "sample sensitiv…". Not every byte resolves, which is normal for a single-pass timing channel.*

> Full logs: `logs/02_spectre_O2.txt`, `logs/02_spectre_O0.txt`

### 3.2 Meltdown — `isec-tugraz/meltdown`

Build: clean (`make` builds `test`, `kaslr`, `reliability`, `secret`,
`physical_reader`, `memdump`).

**Demo #1, `./test` (auto-config self-test) — passed, but note what it proves.**

```
taskset 0x1 ./test
Expect: Don't panic...
   Got: Don't panic...
```

This recovered the string correctly, **but `test` reads the program's *own*
user-space string** (`libkdump_read((size_t)(test + index))`, where `test`
points into the process's `.rodata`). So it validates that the **Flush+Reload
side channel and the transient-execution machinery work on this CPU** — it does
**not** cross the user/kernel boundary and is therefore *not* by itself a
demonstration of Meltdown. A useful detail observed from `libkdump`: with no
Intel TSX present, it falls back to the **signal-handler** fault-handling path
(`config.fault_handling = SIGNAL_HANDLER`) rather than the more reliable TSX
path.

**Demo #2, `./kaslr` (real kernel-boundary read) — an apparent success that
turned out to be noise.** This was the most instructive part of the experiment.

`kaslr` is a genuine arbitrary-read test, not just a "locate the kernel" trick.
It writes `'X'` into its own page, obtains that page's **physical** address via
`/proc/self/pagemap` (hence root), then scans candidate direct-physical-map
bases and performs `libkdump_read(phys + base)` — a read of the **kernel-only**
direct-map *alias* of its own page. It stops when the recovered byte `== 'X'`.

```
sudo taskset 0x1 ./kaslr
[+] Direct physical map offset: 0xffff905c00000000
exit=0
```

At face value this looks like Meltdown worked. But three things exposed it as
noise:
(a) the vendor and kernel both report the CPU as Meltdown-immune (`RDCL_NO`);
(b) `kaslr` runs with `config.retries = 10, measurements = 1` and **stops at the
first byte that happens to read `'X'`** — a single noisy measurement anywhere in
a huge offset scan is enough to declare victory at a wrong offset; and most
tellingly
(c) **re-running `kaslr` reported a *different* offset each time** —
`0xffff905c00000000` on one run and `0xffff8f2280000000` on the next. A genuine
direct-physical-map base is randomized **once per boot and then fixed**, so two
different answers within one boot is definitive proof that the "offset" is a
random artifact, not a real leak.

**Verification with `./reliability` — the decisive test.** `reliability` reads
the same kernel direct-map alias but writes a **fresh random secret byte every
iteration** and reports a live success rate. Noise cannot track a changing
random byte, so this cleanly separates a real leak from a lucky hit:

```
sudo taskset 0x1 ./reliability 0xffff905c00000000
[+] Setting physical offset to 0xffff905c00000000
[\] Success rate: 0.00% (read N values)      # 0.00%–0.38% observed across runs
```

**Success rate ≈ 0% — i.e. pure chance.** Because a fresh *random* secret byte
is written every iteration, a real Meltdown leak would score near **100%**,
while noise is bounded by random guessing at **1/256 ≈ 0.39%**. Observed runs
landed between **0.00% and 0.38%** — squarely in the noise band — so the attack
recovered the secret no better than chance (0.00% means not a single successful
kernel read).

A subtle but important point about the `read N values` counter: `reliability`
only tallies a "value" after it fails to read anything **1000 consecutive
times** (it treats a transient read of `0` as "no data" and retries). So a *low*
value-count paired with `0.00%` is not a weak sample — it is the signature of the
CPU returning **zeros for every transient kernel read**, which is exactly what
the `RDCL_NO` hardware fix does. The longer run that did accumulate thousands of
reads still sat at `0.38%` (≈ 1/256). Either way, the `kaslr` "offset" was a
**false positive** (confirmed by the differing offsets across runs above), and
Meltdown does **not** leak kernel memory on this machine.

**Conclusion.** The `meltdown: Not affected` / `RDCL_NO` verdict is real: the
i5-8265U (Whiskey Lake) carries the silicon fix, so the CPU never forwards
kernel data to the transient instructions — there is nothing for Flush+Reload to
recover, and no amount of *software* reconfiguration (including `mitigations=off`)
would change that. The methodological lesson is worth stating plainly: a PoC
that prints a success banner is **not** proof; a quantitative, randomized
re-test is what distinguishes a genuine leak (success rate near 100%) from noise
(≈ 1/256).

![Meltdown test self-check: Expect equals Got](screenshots/03_meltdown_test.png)
*Figure 3 — `./test` auto-config self-test: `Expect` == `Got` (channel works on the program's own memory — not a boundary crossing).*

![kaslr reports a false-positive offset and reliability shows 0.00%](screenshots/03_meltdown_kaslr.png)
*Figure 4 — `./kaslr` prints offset `0xffff8f2280000000` (a different value from the earlier run's `0xffff905c00000000` → noise), and `./reliability` reports `Success rate: 0.00%` — no kernel memory leaked.*

> Logs: `logs/03_meltdown_test.txt`, `logs/03_meltdown_kaslr_root.txt`, `logs/03_meltdown_reliability.txt`

#### On the `mitigations=off` reboot (deliberately *not* performed)

The assignment's fallback — add `mitigations=off` to `GRUB_CMDLINE_LINUX_DEFAULT`,
`update-grub`, reboot, re-test — disables the kernel's **software** mitigations,
chiefly **KPTI**. KPTI defends against Meltdown by unmapping the kernel from
user page tables. But on this CPU Meltdown is blocked **in hardware**
(`RDCL_NO`), independently of KPTI. Turning KPTI off would remove a protection
that is irrelevant to whether Meltdown works here, and would **not** cause the
PoC to leak — it only lowers the machine's security for no experimental gain.
The "disabled-mitigations" condition only revives Meltdown on **pre-Whiskey-Lake**
silicon that relied on KPTI alone. The reboot was therefore skipped, and this
negative result is attributed to its true cause: a **hardware fix**.

### 3.3 Summary of outcomes

| Attack | Expectation from §0–§1 | Result | Root cause |
|---|---|---|---|
| Spectre v1 (user-space PoC) | Should work | ✅ Partly recovered: 16/34 bytes (at `-O0`) | User-space gadget not covered by kernel mitigations |
| Meltdown `test` (own memory) | Channel should work | ✅ Channel validated | Flush+Reload works; no boundary crossed |
| Meltdown `kaslr` (kernel read) | Should fail | ⚠️ False-positive banner | Differing offsets across runs (`0xffff905c…` vs `0xffff8f22…`); stops at first noisy `'X'` |
| Meltdown `reliability` (verify) | Should fail | ❌ ≈0% (0.00–0.38%, ≤ 1/256 = noise) | `RDCL_NO` silicon fix (hardware) |

---

## 4. Fixes: Software and Hardware

### Software mitigations

**Meltdown → KPTI / KAISER.** Kernel Page-Table Isolation unmaps (almost all)
kernel pages while running in user mode, so there is no kernel mapping for a
transient load to reach. Effective but costs extra TLB flushes on every
syscall/interrupt. Shipped in Linux as `pti` and controllable via the
`pti=`/`mitigations=` kernel command line.

**Spectre v1 → serialization & masking.** Because the gadget is ordinary
application code, the fix is per-gadget, not global:
- `lfence` (a speculation barrier) between the bounds check and the dependent
  load stops speculation from racing ahead.
- **Index masking** (`x &= array1_size - 1`, as a power-of-two clamp) forces the
  speculative index in-bounds even under misprediction.
- Compiler/analysis help: MSVC `/Qspectre`, Linux's `array_index_nospec()`, and
  the kernel's `__user` pointer sanitization seen in §1.

**Spectre v2 (branch-target injection) → `retpoline`, IBRS/eIBRS, IBPB** — visible
in §1 as "Enhanced / Automatic IBRS", included for completeness.

**Blanket switch.** `mitigations=on/off` toggles the whole set; `off` is a
testing aid that trades security for speed and was intentionally not used here
(see §3.2).

### Hardware fixes

- **Meltdown in silicon (`RDCL_NO`).** From Whiskey Lake / Coffee Lake-Refresh
  (late 2018) onward — **including the i5-8265U used here** — Intel prevents a
  faulting load from forwarding data to dependent µops. The CPU advertises this
  via the `RDCL_NO` bit in `IA32_ARCH_CAPABILITIES`; the OS then skips KPTI
  entirely. **This is the fix this report actually observed.**
- **Enhanced IBRS (eIBRS)** and related MSR-advertised capabilities
  (`MD_CLEAR`/`flush_l1d` for MDS/L1TF family) move Spectre-v2 and
  data-sampling defenses into hardware/microcode, reducing the performance cost
  of the software-only equivalents.
- **Residual Spectre v1.** No general hardware fix exists for bounds-check
  bypass; it remains a software-discipline problem, which is why `spectre_v1`
  still reads *Mitigation*, not *Not affected*, in §1 — and why the user-space
  PoC in §3.1 still succeeded.

**Takeaway.** This machine cleanly separates the two eras: Meltdown is closed by
*hardware* and could not be reproduced, while Spectre v1 — which hardware still
does not fully solve — was reproduced successfully. A negative Meltdown result
with the correct hardware explanation is as informative as the positive Spectre
result.

---

## Appendix: Reproduction

```bash
# Environment
lscpu | grep -E "Model name|Flags"; uname -r; cat /etc/os-release | head -2
grep . /sys/devices/system/cpu/vulnerabilities/*

# Spectre (no root)
git clone https://github.com/flxwu/spectre-attack-demo && cd spectre-attack-demo
gcc -std=c99 -O2 spectre.c -o spectre && ./spectre     # leaked nothing here
gcc -std=c99 -O0 spectre.c -o spectre && ./spectre     # recovered the secret

# Meltdown
git clone https://github.com/isec-tugraz/meltdown && cd meltdown && make
taskset 0x1 ./test                 # channel self-test (own memory) — works
sudo taskset 0x1 ./kaslr           # prints an offset, but it is a noise false-positive
sudo taskset 0x1 ./reliability 0xffff905c00000000   # verify: ~0% = noise (RDCL_NO holds)
```

All raw logs are under [`logs/`](logs/); screenshots under
[`screenshots/`](screenshots/).

*Prepared as authorized university coursework. All memory accesses were local to
a single machine; no external system was targeted.*
