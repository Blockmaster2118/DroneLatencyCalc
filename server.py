import socket
import time
import threading
import av
import struct
from collections import deque

last_packet_time = time.perf_counter()

all_latencies = []
per_second_avgs = []
per_second_sums = []

running = True

UDP_IP = "127.0.0.1"
UDP_PORT = 5500

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((UDP_IP, UDP_PORT))
sock.settimeout(1.0)

sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024 * 1024)

decoder = av.codec.CodecContext.create('h264', 'r')

buffer = bytearray()
timestamps = deque()

latencies = []
send_times_window = []
decode_times_window = []
last_print = time.perf_counter()

def timeout_watcher():
    global last_packet_time, running

    while running:
        now = time.perf_counter()

        if now - last_packet_time > 5:
            print("\n[INFO] No packets for 5 seconds. Stopping...\n")
            print_final_stats()

            running = False
            break 

        time.sleep(1)

def record_latency(latency_ms, send_time, decode_time):
    global latencies, send_times_window, decode_times_window
    global last_print, all_latencies, per_second_avgs

    latencies.append(latency_ms)
    all_latencies.append(latency_ms)

    send_times_window.append(send_time)
    decode_times_window.append(decode_time)

    now = time.perf_counter()

    if now - last_print >= 1.0:
        if latencies:
            avg = sum(latencies) / len(latencies)
            min_l = min(latencies)
            max_l = max(latencies)
            total_latency = sum(latencies)
            per_second_sums.append(total_latency)
            span_latency = (max(decode_times_window) - min(send_times_window)) * 1000

            print(
                f"[1s Stats] "
                f"avg={avg:.2f} ms | "
                f"min={min_l:.2f} ms | "
                f"max={max_l:.2f} ms | "
                f"sum={total_latency:.2f} ms | "
                f"span={span_latency:.2f} ms | "
                f"frames={len(latencies)}"
            )

            per_second_avgs.append(avg)

        latencies.clear()
        send_times_window.clear()
        decode_times_window.clear()
        last_print = now

def decode_loop():
    global buffer, timestamps, running

    while running:
        if not buffer:
            time.sleep(0.001)
            continue

        try:
            CHUNK_SIZE = 4096  

            if len(buffer) < CHUNK_SIZE:
                continue

            chunk = buffer[:CHUNK_SIZE]
            del buffer[:CHUNK_SIZE]

            packet = av.packet.Packet(bytes(chunk))
            frames = decoder.decode(packet)

            for frame in frames:
                decode_time = time.perf_counter()

                if timestamps:
                    send_time = timestamps.pop()
                    timestamps.clear()

                    latency_ms = (decode_time - send_time) * 1000

                    print(f"[Frame Latency] {latency_ms:.2f} ms")
                    record_latency(latency_ms, send_time, decode_time)

        except Exception:
            pass

def print_final_stats():
    if not all_latencies:
        print("No data collected.")
        return

    total_frames = len(all_latencies)
    avg_frame_latency = sum(all_latencies) / total_frames
    min_latency = min(all_latencies)
    max_latency = max(all_latencies)

    avg_per_second = (
        sum(per_second_avgs) / len(per_second_avgs)
        if per_second_avgs else 0
    )

    avg_sum_per_second = (
        sum(per_second_sums) / len(per_second_sums)
        if per_second_sums else 0
    )

    print("========== FINAL STATS ==========")
    print(f"Total Frames: {total_frames}")
    print(f"Avg Frame Latency: {avg_frame_latency:.2f} ms")
    print(f"Min Frame Latency: {min_latency:.2f} ms")
    print(f"Max Frame Latency: {max_latency:.2f} ms")
    print(f"Avg Per-Second Latency: {avg_per_second:.2f} ms")
    print(f"Avg Sum Per Second: {avg_sum_per_second:.2f} ms") 
    print("=================================")

threading.Thread(target=timeout_watcher, daemon=True).start()
threading.Thread(target=decode_loop, daemon=True).start()

print("[Edge] Listening...")

while running:
    try:
        packet, _ = sock.recvfrom(65536)
    except socket.timeout:
        continue

    last_packet_time = time.perf_counter()

    send_time = struct.unpack("d", packet[:8])[0]
    timestamps.append(send_time)

    buffer.extend(packet[8:])

print("[Edge] Shutdown complete.")