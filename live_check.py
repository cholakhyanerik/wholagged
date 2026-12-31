"""A one-off look at a real Mac (WL-169); this branch is deleted afterwards."""
import statistics, subprocess, sys, time
from wholagged import checks, gateway, i18n, icmp

fell_back = []
command = icmp._ping_subprocess
icmp._ping_subprocess = lambda ip, ms: (fell_back.append(ip), command(ip, ms))[1]
seen = {"ours": 0, "others": 0}
match = icmp.is_echo_reply
def counting(packet, seq, payload):
    ok = match(packet, seq, payload)
    seen["ours" if ok else "others"] += 1
    if not ok and seen["others"] < 4:
        print("   not ours:", len(packet), packet[:28].hex())
    return ok
icmp.is_echo_reply = counting

def show(name, rtts):
    got = [r for r in rtts if r is not None]
    print(f"{name}: {len(got)}/{len(rtts)}", f"median {statistics.median(got):.3f} max {max(got):.3f} ms" if got else "", flush=True)

print(sys.platform, sys.version.split()[0])
gw = gateway.default_gateway()
print("gateway found:", gw is not None)
other = subprocess.Popen(["ping", "-i", "0.2", "-c", "15", "127.0.0.1"], stdout=subprocess.DEVNULL)
show("loopback, next to another ping", icmp.ping_series("127.0.0.1", 20, 1000, gap_s=0.1))
other.wait(20)
show("24 at once on loopback", checks.parallel(icmp.ping, ["127.0.0.1"] * 120, workers=24))
for name, ip in (("gateway", gw), ("1.1.1.1", "1.1.1.1"), ("8.8.8.8", "8.8.8.8")):
    if ip:
        show(name, icmp.ping_series(ip, 5, 1000))
        show(f"{name} by the command", [command(ip, 1000) for _ in range(3)])
for ip in ("192.0.2.1", "240.0.0.1", "255.255.255.255"):
    start = time.perf_counter()
    print(ip, icmp.ping(ip, 500), f"{time.perf_counter() - start:.3f} s")
print("fell back:", len(fell_back), "| packets:", seen)
print("languages:", i18n._macos_user_languages(), "->", i18n.system_language())
assert not fell_back
assert icmp.ping("127.0.0.1") is not None
