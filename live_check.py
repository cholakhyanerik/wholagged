"""Ours (kernel time and own clock) and the system's ping take turns, idle and with every core busy."""
import os, socket, statistics, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from wholagged import icmp

print(sys.platform, "SO_TIMESTAMP in socket:", hasattr(socket, "SO_TIMESTAMP"))
stamps = icmp._TIMESTAMPS
used = [0, 0]
real_arrival = icmp.arrival_time
def arrival(control, stamps):
    got = real_arrival(control, stamps); used[got is not None] += 1; return got
icmp.arrival_time = arrival

def compare(ip):
    rows = {"kernel": [], "own clock": [], "command": []}
    for _ in range(30):
        rows["kernel"].append(icmp.ping(ip, 1000)); time.sleep(0.03)
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
        icmp._TIMESTAMPS, keep = {}, icmp._TIMESTAMPS
        with sock: rows["own clock"].append(icmp._ping_socket(sock, ip, 1000))
        icmp._TIMESTAMPS = stamps; time.sleep(0.03)
        rows["command"].append(icmp._ping_subprocess(ip, 1000)); time.sleep(0.03)
    return rows

def words(rtts):
    got = [r for r in rtts if r is not None]
    jitter = statistics.mean(abs(a - b) for a, b in zip(got, got[1:]))
    return f"{len(got)}/{len(rtts)} median {statistics.median(got):6.2f} max {max(got):6.1f} jitter {jitter:5.2f}"

for title, busy in (("idle", 0), ("busy", 2 * min(os.cpu_count(), 4))):
    hogs = [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(busy)]
    try:
        time.sleep(0.5)
        for ip in ("1.1.1.1", "8.8.8.8"):
            for name, rtts in compare(ip).items():
                print(f"{title} {ip} {name:9} {words(rtts)}", flush=True)
    finally:
        for hog in hogs: hog.kill()
print("without / with the kernel's time:", used)
