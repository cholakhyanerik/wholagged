"""A one-off look at a real Mac (WL-169); this branch is deleted afterwards. Ours and the system's ping take turns."""
import statistics, time
from concurrent.futures import ThreadPoolExecutor
from wholagged import checks, icmp

def compare(ip):
    ours, command = [], []
    for _ in range(40):
        ours.append(icmp.ping(ip, 1000)); time.sleep(0.05)
        command.append(icmp._ping_subprocess(ip, 1000)); time.sleep(0.05)
    return ours, command

def words(rtts):
    got = [r for r in rtts if r is not None]
    jitter = statistics.mean(abs(a - b) for a, b in zip(got, got[1:]))
    return f"{len(got)}/{len(rtts)} median {statistics.median(got):6.1f} max {max(got):6.1f} jitter {jitter:5.1f}"

for title, hosts in (("one at a time", ["1.1.1.1"]), ("three at once", ["1.1.1.1", "8.8.8.8", "9.9.9.9"]) ):
    print(title)
    with ThreadPoolExecutor(len(hosts)) as pool:
        for ip, (ours, command) in zip(hosts, pool.map(compare, hosts)):
            print(f"  {ip:8} ours    {words(ours)}\n  {ip:8} command {words(command)}", flush=True)
